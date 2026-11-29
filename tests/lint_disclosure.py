#!/usr/bin/env python3
"""Disclosure guard: nothing in the tree or the history names the owner's lab.

This repository is public and was cut from a working lab. Before its first
commit, an identifier scan found the lab address of the Pi in a unit test and
the host's name in the deployed unit's header, and both were removed before
they were committed (docs/METHODOLOGY.md, F7). This check makes that scan part
of the gate.

Two layers:

- The owner's denylist: host names, internal names, address ranges and
  anything else that would map the lab. It is deliberately not in this
  repository, because a denylist is itself a map. It is read from, in order,
  $HBCC_DENYLIST (one entry per line; a CI secret), the file named by
  $HBCC_DENYLIST_FILE, or ~/.config/hbcc/denylist: the same sources and format
  as the owner's site gate. An entry is matched as a whole word, case
  insensitive; an entry starting "re:" is a regular expression. On CI an empty
  denylist fails the check. Elsewhere it prints a warning and runs the second
  layer alone, because a reader who clones this repository cannot hold the
  owner's list.
- Generic patterns that need no list: e-mail addresses other than the
  accepted ones, MAC addresses, and the shapes of common credentials.

Both layers read every tracked text file, and the author and committer of
every commit. A finding prints the file, the line and the kind of match, never
the matched text: CI logs of a public repository are public.

Exit code 1 on any finding.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from _repo import ROOT, in_ci, read_texts, report, tracked_files

# Commit identities and addresses that are meant to be public: GitHub's no-reply
# form for users and bots, GitHub's own committer, the assistant's commits, the
# contact the owner publishes on his site, and the reserved example domains.
# GitHub commits as noreply@github.com every merge made in its web interface,
# every Dependabot commit and the merge that CI tests for a pull request.
ACCEPTED_EMAIL = re.compile(
    r"(?:^|@)(?:users\.noreply\.github\.com|anthropic\.com|example\.(?:com|org|net))$"
    r"|^noreply@github\.com$|^jerzy\.siwecki@me\.com$", re.IGNORECASE)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
MAC = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
# Prefixes are split so that this file does not match itself.
CREDENTIALS = {
    "private key": re.compile("-----BEGIN [A-Z ]*" + "PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]|github" + r"_pat)_[A-Za-z0-9_]{20,}"),
    "AWS access key id": re.compile(r"\b(?:AK" + r"IA|AS" + r"IA)[0-9A-Z]{16}\b"),
    "Slack token": re.compile(r"\bxo" + r"x[abprs]-[A-Za-z0-9-]{10,}"),
    "Google API key": re.compile(r"\bAI" + r"za[0-9A-Za-z_-]{35}\b"),
}


Entry = tuple[int, re.Pattern[str]]


def load_denylist() -> tuple[list[Entry], str, list[str]]:
    """Numbered entries, where they came from, and the entries that would not compile.

    An entry is reported by its number among the entries, never by its text: the denylist
    is itself a map of the lab."""
    text = os.environ.get("HBCC_DENYLIST")
    source = "$HBCC_DENYLIST"
    if not text:
        named = os.environ.get("HBCC_DENYLIST_FILE")
        path = Path(named) if named else Path.home() / ".config" / "hbcc" / "denylist"
        source = "$HBCC_DENYLIST_FILE" if named else "~/.config/hbcc/denylist"
        if path.is_file():
            text = path.read_text(encoding="utf-8")
    entries: list[Entry] = []
    errors: list[str] = []
    lines = [raw.strip() for raw in (text or "").splitlines()]
    for number, line in enumerate((x for x in lines if x and not x.startswith("#")), 1):
        pattern = (line[3:] if line.startswith("re:")
                   else r"(?<![\w])" + re.escape(line) + r"(?![\w])")
        try:
            entries.append((number, re.compile(pattern, re.IGNORECASE)))
        except re.error:
            errors.append(f"denylist entry {number} is not a valid regular expression")
    return entries, source, errors


def commit_identities() -> list[str] | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "log", "--all", "--format=%an%x00%ae%x00%cn%x00%ce"],
            capture_output=True, text=True, timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return sorted(set(out.splitlines()))


def scan_text(where: str, text: str, deny: list[Entry]) -> list[str]:
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        for entry, rx in deny:
            if rx.search(line):
                problems.append(f"{where}:{number}: denylist entry {entry} matched")
        for m in EMAIL.finditer(line):
            if not ACCEPTED_EMAIL.search(m.group(0)):
                problems.append(f"{where}:{number}: an e-mail address outside the accepted set")
        if MAC.search(line):
            problems.append(f"{where}:{number}: a MAC address")
        for kind, rx in CREDENTIALS.items():
            if rx.search(line):
                problems.append(f"{where}:{number}: the shape of a {kind}")
    return problems


def scan_identities(identities: list[str], deny: list[Entry]) -> list[str]:
    problems = []
    for n, identity in enumerate(identities, 1):
        names_and_emails = identity.split("\0")
        for value in names_and_emails[1::2]:
            if not ACCEPTED_EMAIL.search(value):
                problems.append(f"commit identity {n}: an e-mail outside the accepted set")
        for value in names_and_emails:
            if any(rx.search(value) for _, rx in deny):
                problems.append(f"commit identity {n}: a denylist entry matched")
    return problems


def main() -> int:
    paths = tracked_files()
    texts = read_texts(paths)
    if not texts:
        return report("lint-disclosure", ["no files to check; an empty check is not a pass"], "")
    deny, source, problems = load_denylist()
    if not deny:
        if in_ci():
            problems.append("no denylist on CI: set the repository secret HBCC_DENYLIST, for "
                            "Actions and for Dependabot")
        else:
            print(f"lint-disclosure: WARNING no denylist at {source}: the owner's lab "
                  "identifiers are NOT being checked, only the generic patterns",
                  file=sys.stderr)
    for rel, text in sorted(texts.items()):
        problems += scan_text(rel, text, deny)
    identities = commit_identities()
    if identities is None:
        problems.append("git log could not be read; commit identities not checked")
    else:
        problems += scan_identities(identities, deny)
    denylist = f"{len(deny)} denylist entries from {source}" if deny else "no denylist"
    return report("lint-disclosure", problems,
                  f"{len(texts)} files and {len(identities or [])} commit identities, {denylist}")


if __name__ == "__main__":
    sys.exit(main())
