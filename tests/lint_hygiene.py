#!/usr/bin/env python3
"""Repository hygiene: transfer files, developer paths, and versions that agree.

Each check exists because its absence shipped in one of the owner's other
repositories (ENGINEERING.md, section 2, "Hygiene jobs"):

- no tracked *.patch or *.diff file: transfer artefacts committed by reflex;
- no absolute developer path (a home directory under /Users or /home) in any
  tracked text file;
- the newest changelog entry has a four-part version whose first three parts
  are sfgeo.py's VERSION, and on a tag push the tag names that entry;
- every older entry names its tag or says it has none, and every v-tag in the
  repository has an entry that names it.

Versions are compared as tuples of numbers, never as text: "0.1.10" sorts
above "0.1.9" (ENGINEERING.md, section 4).

Exit code 1 on any problem.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

from _repo import ROOT, in_ci, read_texts, report, tracked_files

# Assembled from parts, so the pattern does not match this file's own source.
HOME = "/" + "Users" + "/", "/" + "home" + "/"
DEV_PATH = re.compile("(?:" + "|".join(re.escape(h) for h in HOME) + ")[A-Za-z0-9._-]+")

HEADING = re.compile(
    r"^## (?P<version>\d+(?:\.\d+){2,3}), (?P<date>\d{4}-\d\d-\d\d)"
    r"(?: \((?P<note>[^)]*)\))?$")
REPO_HEADING = re.compile(r"^## Repository, (?P<date>\d{4}-\d\d-\d\d) \((?P<note>[^)]*)\)$")
TAG_IN_NOTE = re.compile(r"\btag (v\d+(?:\.\d+){2,3})\b")
KINDS = {"feature", "fix", "fix-notable", "security", "docs", "internal", "retire"}
VERSION_RE = re.compile(r'^VERSION = "(\d+\.\d+\.\d+)"$', re.M)


def key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def patch_files(paths: list[str]) -> list[str]:
    return [f"transfer artefact tracked: {p}" for p in paths
            if p.endswith((".patch", ".diff"))]


def developer_paths(texts: dict[str, str]) -> list[str]:
    problems = []
    for rel, text in sorted(texts.items()):
        for number, line in enumerate(text.splitlines(), 1):
            if DEV_PATH.search(line):
                problems.append(f"absolute developer path at {rel}:{number}")
    return problems


def changelog_entries(text: str) -> list[dict[str, str]]:
    entries = []
    for line in text.splitlines():
        if not line.startswith("## "):
            continue
        m = HEADING.match(line) or REPO_HEADING.match(line)
        if m is None:
            entries.append({"bad": line})
            continue
        entries.append({k: v or "" for k, v in m.groupdict().items()} | {"line": line})
    return entries


def git_tags() -> list[str] | None:
    """The v-tags git knows, or None when this clone cannot know them."""
    try:
        shallow = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--is-shallow-repository"],
            capture_output=True, text=True, timeout=15, check=True).stdout.strip()
        out = subprocess.run(["git", "-C", str(ROOT), "tag", "-l", "v*"],
                             capture_output=True, text=True, timeout=15, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    tags = out.split()
    if not tags and shallow == "true":
        return None
    return tags


def versions(changelog: str, sfgeo_source: str, tags: list[str] | None) -> list[str]:
    problems: list[str] = []
    entries = changelog_entries(changelog)
    for entry in entries:
        if "bad" in entry:
            problems.append(f"CHANGELOG heading not in the documented form: {entry['bad']!r}")
    entries = [e for e in entries if "bad" not in e]
    if not entries:
        return problems + ["CHANGELOG.md has no entry"]

    code = VERSION_RE.search(sfgeo_source)
    if code is None:
        return problems + ['sfgeo.py declares no VERSION = "X.Y.Z"']

    top = entries[0]
    if not top.get("version"):
        problems.append("the newest CHANGELOG entry carries no version")
    else:
        parts = top["version"].split(".")
        if len(parts) != 4:
            problems.append(f"newest entry {top['version']} does not have four parts")
        elif ".".join(parts[:3]) != code.group(1):
            problems.append(f"newest entry {top['version']} does not start with "
                            f"sfgeo.py's VERSION {code.group(1)}")
        kinds = {k.strip() for k in top["note"].split(";")[0].split(",")}
        if not kinds or not kinds <= KINDS:
            problems.append(f"newest entry's kinds {sorted(kinds)} are not from "
                            f"{sorted(KINDS)}")

    seen = [e["version"] for e in entries if e.get("version")]
    if seen != sorted(seen, key=key, reverse=True) or len(set(seen)) != len(seen):
        problems.append(f"CHANGELOG versions are not unique and newest first: {seen}")

    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        ref = os.environ.get("GITHUB_REF_NAME", "")
        if ref != f"v{top.get('version', '')}":
            problems.append(f"tag {ref} does not name the newest CHANGELOG entry "
                            f"{top.get('version')}")

    if tags is None:
        if in_ci():
            problems.append("no tags in this checkout; CI checks out with fetch-depth 0 "
                            "so that this check can run")
        else:
            print("lint-hygiene: tags not available in this clone, changelog-tag check "
                  "not run", file=sys.stderr)
        return problems

    named: set[str] = set()
    for entry in entries:
        named.update(TAG_IN_NOTE.findall(entry["note"]))
        if entry.get("version") and f"v{entry['version']}" in tags:
            named.add(f"v{entry['version']}")
    for entry in entries[1:]:
        has_tag = (bool(TAG_IN_NOTE.search(entry["note"]))
                   or f"v{entry.get('version')}" in tags)
        if not has_tag and "no tag" not in entry["note"]:
            problems.append(f"entry has no tag and does not say why: {entry['line']!r}")
        for tag in TAG_IN_NOTE.findall(entry["note"]):
            if tag not in tags:
                problems.append(f"entry names {tag}, which does not exist: {entry['line']!r}")
    for tag in tags:
        if tag not in named:
            problems.append(f"tag {tag} has no CHANGELOG entry that names it")
    return problems


def main() -> int:
    paths = tracked_files()
    if not paths:
        return report("lint-hygiene", ["no files to check; an empty check is not a pass"], "")
    texts = read_texts(paths)
    # The standard spells out the pattern it forbids (section 2, "Hygiene jobs"),
    # and a term-level check cannot tell a mention from a use: exempt by name.
    scanned = {rel: text for rel, text in texts.items() if rel != "ENGINEERING.md"}
    problems = patch_files(paths) + developer_paths(scanned)
    problems += versions(texts.get("CHANGELOG.md", ""), texts.get("sfgeo.py", ""), git_tags())
    return report("lint-hygiene", problems,
                  f"{len(paths)} files, versions and tags agree")


if __name__ == "__main__":
    sys.exit(main())
