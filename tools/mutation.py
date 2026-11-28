#!/usr/bin/env python3
"""Mutation probe: break each guarantee on purpose, in a copy, and watch the
check that claims to guard it fail.

A check that has never been observed failing is not evidence (ENGINEERING.md,
section 3). This copies the repository to a temporary directory, applies one
mutant at a time to sfgeo.py or to its unit there, runs each check named as
that mutant's killer on its own, and requires every one of them to fail. The
unmutated copy has to pass all of them first, or a killed mutant would prove
nothing.

The hash pins in tests/lint_claims.py are left out (--without-pins). A pin
fails on any change to the file it pins, so it would kill every mutant and
show nothing. The question here is whether the behaviour checks notice, which
is what will guard the privacy rule on the day sfgeo.py changes on purpose and
the pin moves with it.

Each mutant's text must occur exactly once in the file, so a mutant cannot go
stale without failing this probe. The repository itself is never modified.
Measured cost on 2026-11-28: 33 to 34 seconds on Python 3.13, most of it in
the baseline and in the three mutants killed by a full run of the privacy test.

Exit code 1 if any mutant survives a killer, if the unmutated copy fails, or if
a mutant no longer applies.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".mypy_cache", ".ruff_cache",
                                ".coverage*", "htmlcov")
CLAIMS = "lint_claims"


@dataclass(frozen=True)
class Mutant:
    name: str
    breaks: str
    path: str
    edits: tuple[tuple[str, str], ...]
    killers: tuple[str, ...]


PRIVACY = "test_privacy.PrivacyInvariant."
UNIT = "test_sfgeo."
CAPTURE = "test_capture.ProductionCapture.test_capture_path_keeps_tcpdump_quiet"

MUTANTS = (
    Mutant("hook-message", "the last-resort hook prints the exception's message",
           "sfgeo.py",
           (('sys.stderr.write(f"sfgeo: fatal {exc_type.__name__}\\n")',
             'sys.stderr.write(f"sfgeo: fatal {exc_type.__name__}: {exc}\\n")'),),
           (PRIVACY + "test_fatal_errors_print_the_type_only",)),
    Mutant("thread-hook-message", "the timer thread's hook prints the message",
           "sfgeo.py",
           (('sys.stderr.write(f"sfgeo: thread fatal {args.exc_type.__name__}\\n")',
             'sys.stderr.write(f"sfgeo: thread fatal {args.exc_type.__name__}: '
             '{args.exc_value}\\n")'),),
           (PRIVACY + "test_fatal_errors_print_the_type_only",)),
    Mutant("tcpdump-stderr", "tcpdump's own messages reach sfgeo's stderr",
           "sfgeo.py",
           (("stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)",
             "stdout=subprocess.PIPE, stderr=None, text=True, bufsize=1)"),),
           (CAPTURE, CLAIMS)),
    Mutant("inet-aton", "the parser pads a truncated address into a full one",
           "sfgeo.py",
           (('raw = socket.inet_pton(socket.AF_INET, parts[1].rsplit(".", 1)[0])',
             'raw = socket.inet_aton(parts[1].rsplit(".", 1)[0])'),),
           (UNIT + "Counting.test_three_part_address_is_a_parse_error", CLAIMS)),
    Mutant("nonpublic-counted", "private and reserved sources are counted",
           "sfgeo.py",
           (("return any(lo <= ip <= hi for lo, hi in self.nonpublic)", "return False"),),
           (UNIT + "Counting.test_nonpublic_sources_are_not_counted",)),
    Mutant("full-hash", "the table keeps the whole HMAC, not 24 bits of it",
           "sfgeo.py",
           ((".digest()[:3]", ".digest()"),),
           (UNIT + "Counting.test_table_holds_24_bit_hashes_only",)),
    Mutant("key-kept", "the daily key survives the change of day",
           "sfgeo.py",
           (("self.key = os.urandom(32)",
             'self.key = getattr(self, "key", None) or os.urandom(32)'),),
           (UNIT + "Windows.test_key_rotates_with_the_day_and_empties_the_table",
            UNIT + "Windows.test_same_address_hashes_differently_under_a_new_key")),
    Mutant("table-kept", "the table survives the change of key",
           "sfgeo.py",
           (("self.seen.clear()", "self.seen.copy()"),),
           (UNIT + "Windows.test_key_rotates_with_the_day_and_empties_the_table",)),
    Mutant("idle-kept", "silent hashes stay in the table",
           "sfgeo.py",
           (("for h in [h for h, t in self.seen.items() if t < cutoff]:", "for h in []:"),),
           (UNIT + "Windows.test_idle_entries_leave_the_table_at_the_boundary",)),
    Mutant("idle-ignored", "every packet counts as a new arrival",
           "sfgeo.py",
           (("if last is None or now - last > self.idle:",
             "if last is None or now - last > 0:"),),
           (UNIT + "Counting.test_repeat_within_idle_counts_once",)),
    Mutant("partial-unmarked", "a window seen in part is reported as whole",
           "sfgeo.py",
           (("if covered < self.window:", "if False:"),),
           (UNIT + "Windows.test_window_seen_in_part_says_so",)),
    Mutant("sigterm-default", "a stop kills sfgeo before it writes its window",
           "sfgeo.py",
           (("signal.signal(signal.SIGTERM, _term)",
             "signal.signal(signal.SIGTERM, signal.SIG_DFL)"),),
           (PRIVACY + "test_sigterm_mid_window",)),
    Mutant("address-field", "a new output field carries the last source",
           "sfgeo.py",
           (('"tracked": len(self.seen),',
             '"tracked": len(self.seen), "last": getattr(self, "last", None),'),
            ('ip = int.from_bytes(raw, "big")',
             'ip = int.from_bytes(raw, "big")\n            self.last = parts[1]')),
           (PRIVACY + "test_input_cut_off_mid_window",)),
    Mutant("parse-error-echo", "a line that does not parse is echoed to stderr",
           "sfgeo.py",
           (("            except OSError:\n                self.parse_err += 1\n",
             "            except OSError:\n                self.parse_err += 1\n"
             "                sys.stderr.write(line)\n"),),
           (PRIVACY + "test_input_cut_off_mid_window",)),
    Mutant("filter-widened", "the capture also takes the proxy's own STUN answers",
           "sfgeo.py",
           (('"and udp[12:4] = 0x2112a442 and not src port 19302")',
             '"and udp[12:4] = 0x2112a442")'),),
           (UNIT + "CaptureFilter.test_filter_is_the_published_one", CAPTURE, CLAIMS)),
    Mutant("core-dumps", "a crash may write a memory image to disk",
           "systemd/sfgeo.service",
           (("\nLimitCORE=0\n", "\nLimitCORE=infinity\n"),),
           (CLAIMS,)),
    Mutant("second-capability", "the service may hold a capability beyond CAP_NET_RAW",
           "systemd/sfgeo.service",
           (("CapabilityBoundingSet=CAP_NET_RAW",
             "CapabilityBoundingSet=CAP_NET_RAW CAP_NET_ADMIN"),),
           (CLAIMS,)),
    Mutant("static-user", "the service runs as a fixed user",
           "systemd/sfgeo.service",
           (("DynamicUser=yes", "DynamicUser=no"),),
           (CLAIMS,)),
)


def run_killer(copy: Path, killer: str) -> tuple[bool, str]:
    """Run one check in the copy: whether it passed, and the end of its output."""
    # No -I here: since Python 3.11 it also keeps the script's directory and the
    # working directory off sys.path, so neither tests/_repo.py nor the test
    # modules would import. The tests start sfgeo.py with -I themselves.
    if killer == CLAIMS:
        cmd = [sys.executable, "tests/lint_claims.py", "--without-pins"]
        cwd = copy
    else:
        cmd = [sys.executable, "-W", "error", "-m", "unittest", "-q", killer]
        cwd = copy / "tests"
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return False, "timed out after 180 s"
    tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-12:])
    return done.returncode == 0, tail


def apply(text: str, mutant: Mutant) -> str | None:
    for old, new in mutant.edits:
        if text.count(old) != 1:
            return None
        text = text.replace(old, new)
    return text


def main() -> int:
    started = time.monotonic()
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="sfgeo-mutation-") as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(ROOT, copy, ignore=IGNORE)

        killers = sorted({k for m in MUTANTS for k in m.killers})
        for killer in killers:
            passed, tail = run_killer(copy, killer)
            if not passed:
                problems.append(f"unmutated copy fails {killer}; fix that before mutating\n"
                                + "\n".join("    " + line for line in tail.splitlines()))
        if problems:
            for p in problems:
                print(f"mutation: FAIL  {p}")
            return 1

        print(f"{'mutant':<20}{'breaks':<56}result")
        for mutant in MUTANTS:
            target = copy / mutant.path
            pristine = target.read_text(encoding="utf-8")
            mutated = apply(pristine, mutant)
            if mutated is None:
                problems.append(f"{mutant.name}: its text is not in {mutant.path} exactly once")
                continue
            target.write_text(mutated, encoding="utf-8")
            try:
                survived = [k for k in mutant.killers if run_killer(copy, k)[0]]
            finally:
                target.write_text(pristine, encoding="utf-8")
            verdict = "killed" if not survived else "SURVIVED " + ", ".join(survived)
            print(f"{mutant.name:<20}{mutant.breaks:<56}{verdict}")
            for k in survived:
                problems.append(f"{mutant.name} survived {k}")

    for p in problems:
        print(f"mutation: FAIL  {p}")
    if problems:
        return 1
    print(f"mutation: OK    {len(MUTANTS)} mutants, each killed by every check named "
          f"for it, {time.monotonic() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
