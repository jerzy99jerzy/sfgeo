#!/usr/bin/env python3
"""README's map of the repository, checked against the tree in both directions.

A map drawn once goes stale at the first rename. In another of the owner's
repositories one did for four sprints, caught by a reader rather than by a
review (ENGINEERING.md, section 8, "A diagram is a claim about the tree"). Two
directions, and both fail:

- a name the map draws that is not in the tree, which a rename or a removal
  leaves behind;
- a file in the tree the map does not draw, which a new file leaves behind.

The map is orientation, not an inventory: the contents of the directories in
SUMMARISED are represented by the directory itself.

Exit code 1 on any problem.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from _repo import ROOT, report, tracked_files

MAP = re.compile(r"^```text\n(sfgeo/\n.*?)^```", re.M | re.S)
ENTRY = re.compile(r"[├└]── ([^\s]+)")
SUMMARISED = ("tests/fixtures/", "trend/data/", ".github/")


def drawn() -> set[str]:
    m = MAP.search((ROOT / "README.md").read_text(encoding="utf-8"))
    if m is None:
        raise LookupError("README has no ```text block starting with 'sfgeo/'")
    return {name.rstrip("/") for name in ENTRY.findall(m.group(1))}


def expected(paths: list[str]) -> set[str]:
    names: set[str] = set()
    for rel in paths:
        summary = next((s for s in SUMMARISED if rel.startswith(s)), None)
        if summary is not None:
            names.add(summary.rstrip("/").rsplit("/", 1)[-1])
            continue
        parts = Path(rel).parts
        names.update(parts[:-1])
        names.add(parts[-1])
    return names


def main() -> int:
    paths = tracked_files()
    if not paths:
        return report("lint-layout", ["no files to check; an empty check is not a pass"], "")
    try:
        mapped = drawn()
    except LookupError as exc:
        return report("lint-layout", [str(exc)], "")
    present = expected(paths)
    problems = [f"the map draws {n!r}, which is not in the tree" for n in sorted(mapped - present)]
    problems += [f"{n!r} is in the tree and not on the map" for n in sorted(present - mapped)]
    return report("lint-layout", problems, f"the map draws all {len(mapped)} names in the tree")


if __name__ == "__main__":
    sys.exit(main())
