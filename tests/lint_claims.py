#!/usr/bin/env python3
"""Executable claims: what README.md says about sfgeo, checked against the tree.

A sentence drifts silently; a check drifts loudly (ENGINEERING.md, section 0).
Each check below reads one claim from README.md, finds the same fact in the
code, the unit, the CI workflow, the data or the tests, and fails when the two
disagree. A claim about behaviour is pinned by a test instead; CLAIM_TESTS maps
each such sentence to the test that pins it, and this file fails when either
side of a pair has gone: the sentence from the README, or the test from the
suite.

Run with --without-pins to leave out the two hash pins (sfgeo.py and the
unit's directives). tools/mutation.py does that: a pin fails on any change to
the file it pins, so it would hide whether the other checks notice.

Exit code 1 on any problem.
"""
from __future__ import annotations

import ast
import hashlib
import ipaddress
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

from _repo import ROOT, load_sfgeo, report, tracked_files

README = ROOT / "README.md"
SFGEO = ROOT / "sfgeo.py"
UNIT = ROOT / "systemd" / "sfgeo.service"
WORKFLOW = ROOT / ".github" / "workflows" / "test.yml"

FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.M | re.S)
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
PATH_SPAN = re.compile(
    r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]*)+|[A-Za-z0-9_-]+\.(?:py|md|service))`")

# README sentence (a fragment that must stay in the README) -> test that pins it.
CLAIM_TESTS = {
    "prints only the exception's type":
        "test_privacy.PrivacyInvariant.test_fatal_errors_print_the_type_only",
    "The one message with contents is a GeoIP file that fails to load":
        "test_privacy.PrivacyInvariant.test_geoip_failure_writes_only_the_load_error",
    "sends tcpdump's own messages to `/dev/null`":
        "test_capture.ProductionCapture.test_capture_path_keeps_tcpdump_quiet",
    "No address, and no hash of one, reaches its output":
        "test_privacy.PrivacyInvariant.test_input_cut_off_mid_window",
    "`inet_aton` accepts `1.2.3`":
        "test_sfgeo.Counting.test_three_part_address_is_a_parse_error",
    "drops private, shared (CGNAT), loopback, link-local, multicast and reserved":
        "test_sfgeo.Counting.test_nonpublic_sources_are_not_counted",
    "keeps 24 bits of it":
        "test_sfgeo.Counting.test_table_holds_24_bit_hashes_only",
    "is replaced every day":
        "test_sfgeo.Windows.test_key_rotates_with_the_day_and_empties_the_table",
    "silent for more than ten minutes, counts a new arrival":
        "test_sfgeo.Counting.test_return_after_idle_counts_again",
    "forgets hashes that have been silent for ten minutes":
        "test_sfgeo.Windows.test_idle_entries_leave_the_table_at_the_boundary",
    "the first window after a start, the last before a stop":
        "test_privacy.PrivacyInvariant.test_sigterm_mid_window",
    "`tests/test_trend.py` pins the published result to the data":
        "test_trend.PublishedResult.test_only_russias_share_survives_holm",
}


# --------------------------------------------------------------------------- reading


def readme() -> str:
    return README.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The body of the `## heading` section, up to the next `## `."""
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if m is None:
        raise LookupError(f"README has no '## {heading}' section")
    return m.group(1)


def fences(text: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2)) for m in FENCE.finditer(text)]


def table(text: str, first_header: str) -> list[list[str]]:
    """Rows of the markdown table whose header row starts with first_header."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells and cells[0] == first_header:
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append([c.strip() for c in row.strip().strip("|").split("|")])
            return rows
    raise LookupError(f"README has no table headed '{first_header}'")


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def function(module: ast.Module, name: str, cls: str | None = None) -> ast.FunctionDef:
    scope: list[ast.stmt] = module.body
    if cls is not None:
        scope = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == cls).body
    return next(n for n in scope if isinstance(n, ast.FunctionDef) and n.name == name)


def calls(node: ast.AST, attr: str) -> list[ast.Call]:
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr == attr]


def string_set(module: ast.Module, name: str) -> set[str]:
    for node in module.body:
        if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name):
            return {c.value for c in ast.walk(node.value)
                    if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    raise LookupError(f"no module-level {name}")


def argparse_defaults() -> dict[str, str]:
    out = {}
    for call in calls(function(tree(SFGEO), "main"), "add_argument"):
        option = call.args[0]
        assert isinstance(option, ast.Constant)
        kw = {k.arg: k.value for k in call.keywords}
        action, default = kw.get("action"), kw.get("default")
        if isinstance(action, ast.Constant) and action.value == "store_true":
            out[str(option.value)] = "off"
        elif isinstance(default, ast.Constant):
            out[str(option.value)] = str(default.value)
        else:
            out[str(option.value)] = "?"
    return out


def unit_directives() -> dict[str, str]:
    out = {}
    for line in UNIT.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith(("#", "[")):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------- checks


def check_stdlib_only() -> list[str]:
    """"Python standard library only": every import is stdlib or a file of this tree."""
    problems = []
    if "standard library only" not in readme().lower():
        problems.append("README no longer says 'standard library only'; update this check")
    files = [p for p in tracked_files() if p.endswith(".py")]
    local = {Path(p).stem for p in files}
    for rel in files:
        for node in ast.walk(tree(ROOT / rel)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            for name in names:
                if name not in sys.stdlib_module_names and name not in local:
                    problems.append(f"{rel}: imports {name}, which is not in the standard library")
    return problems


def check_ipv4_parser() -> list[str]:
    """"IPv4 only" and "`inet_pton`, not `inet_aton`": what packet() parses with."""
    source = SFGEO.read_text(encoding="utf-8")
    problems = []
    if "AF_INET6" in source:
        problems.append("sfgeo.py mentions AF_INET6; README says IPv4 only")
    packet = function(tree(SFGEO), "packet", cls="State")
    if not any(isinstance(c.args[0], ast.Attribute) and c.args[0].attr == "AF_INET"
               for c in calls(packet, "inet_pton")):
        problems.append("State.packet does not parse with socket.inet_pton(AF_INET, ...)")
    if calls(packet, "inet_aton"):
        problems.append("State.packet calls inet_aton, which pads '1.2.3' into an address")
    return problems


def capture_argv(sfgeo_bpf: str) -> tuple[list[str], dict[str, str]]:
    """sfgeo's tcpdump command line, from the Popen call in main()."""
    main = function(tree(SFGEO), "main")
    popen, = calls(main, "Popen")
    defaults = argparse_defaults()
    argv = []
    first = popen.args[0]
    assert isinstance(first, ast.List)
    for element in first.elts:
        if isinstance(element, ast.Constant):
            argv.append(str(element.value))
        elif isinstance(element, ast.Attribute):
            argv.append(defaults[f"--{element.attr}"])
        elif isinstance(element, ast.Name) and element.id == "BPF":
            argv.append(sfgeo_bpf)
        else:
            argv.append("?")
    keywords = {k.arg or "": ast.unparse(k.value) for k in popen.keywords}
    return argv, keywords


def check_capture_command() -> list[str]:
    """The tcpdump line under "How it counts" is the one sfgeo starts."""
    sfgeo = load_sfgeo(SFGEO)
    blocks = [b for lang, b in fences(section(readme(), "How it counts")) if lang == "sh"]
    if not blocks:
        return ["README 'How it counts' has no sh block"]
    published = shlex.split(blocks[0].replace("\\\n", " "))
    argv, keywords = capture_argv(sfgeo.BPF)
    problems = []
    if published != argv:
        problems.append(f"README capture command {published} differs from sfgeo's {argv}")
    if keywords.get("stderr") != "subprocess.DEVNULL":
        problems.append("tcpdump's stderr is not subprocess.DEVNULL in sfgeo.py")
    return problems


def check_port_range() -> list[str]:
    """"started with `-ephemeral-ports-range 61000:61039`" is sfgeo's PORT_LO and PORT_HI."""
    sfgeo = load_sfgeo(SFGEO)
    m = re.search(r"-ephemeral-ports-range (\d+):(\d+)", section(readme(), "Running it"))
    if m is None:
        return ["README 'Running it' no longer names -ephemeral-ports-range"]
    problems = []
    if (int(m.group(1)), int(m.group(2))) != (sfgeo.PORT_LO, sfgeo.PORT_HI):
        problems.append(f"README port range {m.group(1)}:{m.group(2)} differs from "
                        f"sfgeo's {sfgeo.PORT_LO}:{sfgeo.PORT_HI}")
    if f"portrange {sfgeo.PORT_LO}-{sfgeo.PORT_HI}" not in sfgeo.BPF:
        problems.append("the capture filter does not use PORT_LO and PORT_HI")
    return problems


def check_options_table() -> list[str]:
    """The options table under "Running it" is sfgeo's argument parser."""
    rows = table(section(readme(), "Running it"), "option")
    published = {r[0].strip("`"): r[1].strip("`") for r in rows}
    code = argparse_defaults()
    if published != code:
        return [f"README options {published} differ from sfgeo's {code}"]
    return []


def check_fields() -> list[str]:
    """The field table is what emit() writes and what the privacy test allows."""
    module = tree(SFGEO)
    emit = function(module, "emit", cls="State")
    code: set[str] = set()
    for node in ast.walk(emit):
        if isinstance(node, ast.Dict):
            code |= {str(k.value) for k in node.keys if isinstance(k, ast.Constant)}
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            code.add(str(node.slice.value))
    published: set[str] = set()
    for row in table(readme(), "field"):
        published |= set(re.findall(r"`([a-z_]+)`", row[0]))
    test = tree(ROOT / "tests" / "test_privacy.py")
    allowed = string_set(test, "WINDOW_KEYS") | {"partial"}
    start_code: set[str] = set()
    for call in calls(function(module, "main"), "dumps"):
        arg = call.args[0]
        if isinstance(arg, ast.Dict) and any(
                isinstance(k, ast.Constant) and k.value == "event" for k in arg.keys):
            start_code = {str(k.value) for k in arg.keys if isinstance(k, ast.Constant)}
    problems = []
    if published != code:
        problems.append(f"README fields {sorted(published)} differ from emit()'s {sorted(code)}")
    if allowed != code:
        problems.append(f"the privacy test allows {sorted(allowed)}, emit() writes {sorted(code)}")
    if start_code != string_set(test, "START_KEYS"):
        problems.append("the start line's keys differ between main() and the privacy test")
    return problems


def check_example_line() -> list[str]:
    """The real line under "How it counts" is consistent with itself and the table."""
    body = section(readme(), "How it counts")
    blocks = [b for lang, b in fences(body) if lang == "json"]
    if not blocks:
        return ["README 'How it counts' has no json block"]
    rec = json.loads(blocks[0])
    problems = []
    m = re.search(r"seen for (\d+) of its (\d+) seconds", body)
    if m is None or (int(m.group(1)), int(m.group(2))) != (rec["covered_s"], rec["window_s"]):
        problems.append("the sentence before the example line does not match its covered_s "
                        "and window_s")
    if rec["new_clients"] != sum(rec["cc"].values()):
        problems.append("the example line's new_clients is not the sum of cc")
    if rec.get("partial", False) != (rec["covered_s"] < rec["window_s"]):
        problems.append("the example line's partial flag does not match its coverage")
    return problems


def check_nonpublic() -> list[str]:
    """The ranges sfgeo drops are the privacy test's, and each is one the README names.

    Not "none of them global": Python's ipaddress calls 224.0.0.0/4 global,
    because multicast is missing from the special-purpose registry it follows.
    """
    sfgeo = load_sfgeo(SFGEO)
    code = set(sfgeo.NONPUBLIC)
    test = string_set(tree(ROOT / "tests" / "test_privacy.py"), "NONPUBLIC")
    problems = []
    if code != test:
        problems.append(f"sfgeo drops {sorted(code)}, the privacy test assumes {sorted(test)}")
    shared = ipaddress.IPv4Network("100.64.0.0/10")
    for cidr in sorted(code):
        net = ipaddress.IPv4Network(cidr)
        if not (net.is_private or net.is_loopback or net.is_link_local or net.is_multicast
                or net.is_reserved or net.subnet_of(shared)):
            problems.append(f"{cidr} is in none of the categories the README names")
    return problems


def check_unit() -> list[str]:
    """What README says about the unit, and the paths it installs to."""
    d = unit_directives()
    running = section(readme(), "Running it")
    problems = []
    wanted = {"DynamicUser": "yes", "AmbientCapabilities": "CAP_NET_RAW",
              "CapabilityBoundingSet": "CAP_NET_RAW", "LimitCORE": "0", "MemoryMax": "64M"}
    for k, v in wanted.items():
        if d.get(k) != v:
            problems.append(f"unit {k}={d.get(k)}, README says {v}")
    exec_start = shlex.split(d.get("ExecStart", ""))
    script = re.search(r"install -D -m 0644 sfgeo\.py (\S+)", running)
    geo = re.search(r"install -D -m 0644 /tmp/tgdb/usr/share/tor/geoip (\S+)", running)
    iface = re.search(r"The unit reads from `(\w+)`", running)
    if not (script and geo and iface):
        return problems + ["README 'Running it' no longer states the install paths and "
                           "the interface"]
    expected = ["/usr/bin/python3", "-I", script.group(1), "--geo", geo.group(1),
                "--iface", iface.group(1)]
    if exec_start != expected:
        problems.append(f"unit ExecStart {exec_start} does not match README's install "
                        f"paths {expected}")
    if argparse_defaults().get("--geo") != geo.group(1):
        problems.append("sfgeo's --geo default is not where README installs the GeoIP file")
    return problems


def check_python_and_ci() -> list[str]:
    """"Python 3.11 or newer" and the CI sentence, against the workflow and the tools."""
    text = readme()
    workflow = WORKFLOW.read_text(encoding="utf-8")
    m = re.search(r"python: \[([^\]]*)\]", workflow)
    if m is None:
        return ["the workflow has no python matrix"]
    matrix = [v.strip().strip("'\"") for v in m.group(1).split(",")]
    floor = min(matrix, key=lambda v: tuple(int(x) for x in v.split(".")))
    problems = []
    for stated in set(re.findall(r"Python (3\.\d+) or newer", text)) or {"(none)"}:
        if stated != floor:
            problems.append(f"README says Python {stated} or newer, "
                            f"the CI matrix starts at {floor}")
    with (ROOT / "pyproject.toml").open("rb") as fh:
        config = tomllib.load(fh)
    if config["tool"]["ruff"]["target-version"] != "py" + floor.replace(".", ""):
        problems.append("ruff's target-version is not the README's Python floor")
    if config["tool"]["mypy"]["python_version"] != floor:
        problems.append("mypy's python_version is not the README's Python floor")
    if "on every push to `main`, on every tag and on every pull request" in text:
        for needed in ("branches: [main]", 'tags: ["v*"]', "pull_request:"):
            if needed not in workflow:
                problems.append(f"README's CI sentence needs '{needed}' in the workflow")
    else:
        problems.append("README no longer states when CI runs; update this check")
    runs = re.findall(r"^\s+run: (.*)$", workflow, re.M)
    if [r for r in runs if "make" in r] != ["make verify"]:
        problems.append(f"the workflow runs {runs}; it calls make verify and nothing else")
    return problems


def check_pins() -> list[str]:
    """The two hashes under "The version behind the published numbers"."""
    body = section(readme(), "The version behind the published numbers")
    sfgeo = load_sfgeo(SFGEO)
    problems = []
    m = re.search(r"^([0-9a-f]{64})  sfgeo\.py$", body, re.M)
    if m is None or m.group(1) != sha256(SFGEO.read_bytes()):
        problems.append("sfgeo.py is not the file whose hash README publishes")
    lines = UNIT.read_bytes().splitlines(keepends=True)
    directives = b"".join(line for line in lines if not line.startswith(b"#"))
    m = re.search(r"gives `([0-9a-f]{64})` for both", body)
    if m is None or m.group(1) != sha256(directives):
        problems.append("the unit's directives are not the ones whose hash README publishes")
    if not re.search(rf"sfgeo {re.escape(sfgeo.VERSION)} produced every country figure", body):
        problems.append(f"README's published version is not sfgeo.py's VERSION {sfgeo.VERSION}")
    if f"at tag `v{sfgeo.VERSION}`" not in body:
        problems.append(f"README does not name the tag v{sfgeo.VERSION}")
    return problems


def check_trend() -> list[str]:
    """The trend output in README is what the script prints on the committed data."""
    body = section(readme(), "The trend test")
    blocks = fences(body)
    commands = [b for lang, b in blocks if lang == "sh"]
    outputs = [b for lang, b in blocks if lang == "text"]
    if not commands or not outputs:
        return ["README 'The trend test' needs an sh block and a text block"]
    argv = shlex.split(commands[0])
    if argv[:2] != ["python3", "trend/trend.py"] or not (ROOT / argv[2]).is_file():
        return [f"README trend command {argv} does not run the committed script on committed data"]
    run = subprocess.run([sys.executable, "-I", *argv[1:]], cwd=ROOT, capture_output=True,
                         text=True, timeout=120)
    problems = []
    if run.returncode != 0 or run.stdout != outputs[0]:
        problems.append("the trend output in README is not what trend/trend.py prints")
    stamps = re.findall(r'^"(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)', (ROOT / argv[2]).read_text(), re.M)
    if any(t != "00:00:00" for _, t in stamps):
        problems.append("trend data holds a time finer than the day; README says daily only")
    return problems


def anchors(markdown: str) -> set[str]:
    """The fragment GitHub gives each heading: lowercased, punctuation dropped,
    spaces made hyphens, a repeated slug numbered."""
    seen: dict[str, int] = {}
    out = set()
    for heading in re.findall(r"^#{1,6} (.+?)\s*$", FENCE.sub("", markdown), re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        out.add(slug if count == 0 else f"{slug}-{count}")
    return out


def check_links() -> list[str]:
    """Every relative link resolves, to a heading where it names one, and every
    repository path named in a code span exists."""
    paths = set(tracked_files())
    dirs = {str(q) for p in paths for q in Path(p).parents if str(q) != "."}
    top = {Path(p).parts[0] for p in paths}
    problems = []
    # ENGINEERING.md is the owner's standard, copied whole: its paths describe
    # a generic repository, not this one.
    for rel in sorted(p for p in paths if p.endswith(".md") and p != "ENGINEERING.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        base = os.path.dirname(rel)
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:", target):
                continue
            path, _, fragment = target.partition("#")
            resolved = os.path.normpath(os.path.join(base, path)) if path else rel
            if resolved not in paths and resolved not in dirs:
                problems.append(f"{rel}: link to {target}, which is not in the tree")
            elif (fragment and resolved.endswith(".md") and resolved in paths
                  and fragment not in anchors((ROOT / resolved).read_text(encoding="utf-8"))):
                problems.append(f"{rel}: link to {target}, a heading {resolved} does not have")
        for span in PATH_SPAN.findall(FENCE.sub("", text)):
            # A path into this tree starts with one of its top-level names; a
            # git ref (`origin/main`) or a branch prefix (`fix/`) does not.
            if span.split("/")[0] not in top:
                continue
            path = span.rstrip("/")
            if "/" in span and path not in paths and path not in dirs:
                problems.append(f"{rel}: names `{span}`, which is not in the tree")
    return problems


def check_claim_tests() -> list[str]:
    """Each behaviour claim is still in README, and its test still exists."""
    text = readme()
    problems = []
    for sentence, test_id in CLAIM_TESTS.items():
        if sentence not in text:
            problems.append(f"README no longer says {sentence!r}; update CLAIM_TESTS")
        module, cls, method = test_id.split(".")
        path = ROOT / "tests" / f"{module}.py"
        found = path.is_file() and any(
            isinstance(n, ast.ClassDef) and n.name == cls and any(
                isinstance(f, ast.FunctionDef) and f.name == method for f in n.body)
            for n in tree(path).body)
        if not found:
            problems.append(f"{test_id}, which pins {sentence!r}, does not exist")
    return problems


def check_architecture() -> list[str]:
    """Every name in the code column of docs/ARCHITECTURE.md's block index exists."""
    path = ROOT / "docs" / "ARCHITECTURE.md"
    rows = table(path.read_text(encoding="utf-8"), "block")
    module = tree(SFGEO)
    defined: set[str] = set()
    for node in module.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        if isinstance(node, ast.ClassDef):
            for item in ast.walk(node):
                if isinstance(item, ast.FunctionDef):
                    defined.add(f"{node.name}.{item.name}")
                if (isinstance(item, ast.Attribute) and isinstance(item.value, ast.Name)
                        and item.value.id == "self"):
                    defined.add(f"{node.name}.{item.attr}")
        if isinstance(node, ast.Assign):
            for target in node.targets:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name):
                        defined.add(name.id)
    problems = []
    if not rows:
        problems.append("docs/ARCHITECTURE.md has an empty block index")
    for row in rows:
        for name in re.findall(r"`([A-Za-z_][A-Za-z0-9_.]*)`", row[1]):
            if name not in defined:
                problems.append(f"block index names {name}, which sfgeo.py does not define")
    return problems


CHECKS: dict[str, Callable[[], list[str]]] = {
    "architecture": check_architecture,
    "stdlib-only": check_stdlib_only,
    "ipv4-parser": check_ipv4_parser,
    "capture-command": check_capture_command,
    "port-range": check_port_range,
    "options-table": check_options_table,
    "fields": check_fields,
    "example-line": check_example_line,
    "nonpublic": check_nonpublic,
    "unit": check_unit,
    "python-and-ci": check_python_and_ci,
    "pins": check_pins,
    "trend": check_trend,
    "links": check_links,
    "claim-tests": check_claim_tests,
}


def main(argv: list[str]) -> int:
    names = [n for n in CHECKS if not ("--without-pins" in argv and n == "pins")]
    problems = []
    for name in names:
        try:
            found = CHECKS[name]()
        except (LookupError, StopIteration, ValueError, AssertionError, OSError,
                tomllib.TOMLDecodeError, subprocess.SubprocessError) as exc:
            found = [f"could not read the claim: {type(exc).__name__}: {exc}"]
        problems += [f"[{name}] {p}" for p in found]
    return report("lint-claims", problems,
                  f"{len(names)} claim checks, {len(CLAIM_TESTS)} claims pinned by tests")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
