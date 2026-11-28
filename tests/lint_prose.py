#!/usr/bin/env python3
"""Prose lint: the parts of docs/WRITING.md a machine can check.

Three checks, each because a rule nobody reads is a preference (ENGINEERING.md,
section 2):

  every tracked text file   no em-dash, and no escape that renders one
  tracked markdown          a provenance label, `[measured]` or a bare
                            [measured: how], is one of the closed set below
  tracked markdown          the "not X, but Y" contrast markers in a document's
                            prose do not exceed that document's ceiling

The third check counts, it cannot judge. A contrast between two technical
claims ("dropped, not wiped") is precision and stays; one built to knock down a
claim nobody made is the first of the three patterns docs/WRITING.md lists as
reading like generated text. So each document has a ceiling, recorded below at
its count after a sound pass, that may fall and may not rise: a new contrast
either replaces an old one or raises the ceiling in this file, where the
decision is visible in the diff. A document missing from the table has a
ceiling of zero. Two documents are exempt from the count: ENGINEERING.md, the
owner's portable standard copied whole from another repository, so that it
stays a copy, and docs/WRITING.md, which spells the markers out to define them.

What it does not check: whether a claim carries a label at all, whether the
label is the right one, or whether a number came from a command. Those stay
with review.

Exit code 1 on any violation.
"""
from __future__ import annotations

import re
import sys

from _repo import read_texts, report, tracked_files

LABELS = ("measured", "reported", "inference", "speculation", "estimate", "to verify")

# Built from code points and fragments, so this file passes its own check.
EM_DASH = chr(0x2014)
EM_DASH_ESCAPE = re.compile("|".join(re.escape(s) for s in (
    "\\" + "u2014", "\\" + "U0000" + "2014", "\\" + "N{EM DASH}",
    "&" + "mdash;", "&#" + "8212;", "&#x" + "2014;")), re.IGNORECASE)

FENCE = re.compile(r"^(```|~~~).*?^\1", re.M | re.S)
SPAN = re.compile(r"`[^`\n]+`")
SPAN_LABEL = re.compile(r"`\[([a-z][a-z ]*?)(?::[^`\]\n]*)?\]`")
BARE_LABEL = re.compile(r"(?<![\]!\\\w`])\[([a-z][a-z ]*?)(?::[^\]\n]*)?\](?![(\[:])")
CHECKBOX = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)\[[ xX~]\]", re.M)

CONTRAST = re.compile("|".join((
    r", not ", r"\brather than\b", r"\binstead of\b", r"\bit is not\b",
    r"\bnot\b[^.;:\n]{1,60}?\bbut\b", r"\bneither\b[^.\n]{1,80}?\bnor\b")), re.IGNORECASE)

CEILINGS: dict[str, int] = {
    "README.md": 4,
    "SECURITY.md": 1,
    "CONTRIBUTING.md": 1,
    "docs/METHODOLOGY.md": 2,
}
EXEMPT = {"ENGINEERING.md", "docs/WRITING.md"}


def blank(match: re.Match[str]) -> str:
    """Replace code with spaces, keeping line breaks so line numbers hold."""
    return re.sub(r"[^\n]", " ", match.group(0))


def prose(text: str) -> str:
    return SPAN.sub(blank, FENCE.sub(blank, text))


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def em_dashes(texts: dict[str, str]) -> list[str]:
    problems = []
    for rel, text in sorted(texts.items()):
        for number, line in enumerate(text.splitlines(), 1):
            if EM_DASH in line:
                problems.append(f"{rel}:{number}: em-dash")
            for m in EM_DASH_ESCAPE.finditer(line):
                problems.append(f"{rel}:{number}: {m.group(0)!r} renders an em-dash")
    return problems


def labels(markdown: dict[str, str]) -> list[str]:
    problems = []
    for rel, text in sorted(markdown.items()):
        stripped = FENCE.sub(blank, text)
        for m in SPAN_LABEL.finditer(stripped):
            if m.group(1) not in LABELS:
                problems.append(f"{rel}:{line_of(stripped, m.start())}: {m.group(0)} "
                                "is not a label from the closed set")
        bare = CHECKBOX.sub(lambda m: m.group(1) + "   ", prose(text))
        for m in BARE_LABEL.finditer(bare):
            if m.group(1) not in LABELS:
                problems.append(f"{rel}:{line_of(bare, m.start())}: {m.group(0)} "
                                "is not a label from the closed set")
    return problems


def contrast_counts(markdown: dict[str, str]) -> dict[str, int]:
    return {rel: len(CONTRAST.findall(prose(text)))
            for rel, text in markdown.items() if rel not in EXEMPT}


def contrasts(markdown: dict[str, str]) -> list[str]:
    problems = []
    for rel, count in sorted(contrast_counts(markdown).items()):
        ceiling = CEILINGS.get(rel, 0)
        if count > ceiling:
            problems.append(f"{rel}: {count} contrast markers, ceiling {ceiling} "
                            "(docs/WRITING.md, pattern 1)")
    for rel in sorted(set(CEILINGS) - set(markdown)):
        problems.append(f"{rel}: has a ceiling here and is not in the tree")
    return problems


def main() -> int:
    texts = read_texts(tracked_files())
    markdown = {rel: text for rel, text in texts.items() if rel.endswith(".md")}
    if not texts or not markdown:
        return report("lint-prose", ["no files to check; an empty check is not a pass"], "")
    if "--counts" in sys.argv:
        for rel, count in sorted(contrast_counts(markdown).items()):
            print(f"{count:3d}  {rel}")
        return 0
    problems = em_dashes(texts) + labels(markdown) + contrasts(markdown)
    return report("lint-prose", problems,
                  f"{len(texts)} text files without an em-dash, labels from the closed set, "
                  f"contrasts within the ceilings of {len(markdown) - len(EXEMPT)} documents")


if __name__ == "__main__":
    sys.exit(main())
