#!/usr/bin/env python3
"""Diagrams: Mermaid that GitHub can parse, a D2 copy that draws the same graph,
and none drawn in ASCII.

GitHub renders Mermaid natively and D2 not at all, so the architecture diagram is
Mermaid in docs/ARCHITECTURE.md and D2 in docs/architecture.d2, whose first line
is the command that renders it. Two copies of one diagram drift; this check
parses both and fails when their nodes, labels, shapes or edges differ, and when
a D2 file lacks its render line.

A semicolon inside a Mermaid statement is a statement separator: the diagram
fails to render while the markdown stays valid, so no other check notices. And a
diagram drawn with dashes and arrows does not render on a phone, cannot be
diffed and falls out of line when a label grows (ENGINEERING.md, section 8).

The ASCII check is narrow on purpose. It flags a code block, other than Mermaid,
with a line that holds a long arrow (`-->`, a drawn `──>`, or `→`) and is not a
shell command. A plain `->` is allowed, because program output uses it.

Exit code 1 on any problem.
"""
from __future__ import annotations

import re
import sys

from _repo import read_texts, report, tracked_files

BLOCK = re.compile(r"^```(\w*)\n(.*?)^```", re.M | re.S)
MERMAID_NODE = re.compile(r'(\w+)(?:\["([^"]*)"\]|\{"([^"]*)"\})')
MERMAID_EDGE = re.compile(r'^(\w+)\s*(?:--\s*"([^"]*)"\s*)?-->\s*(\w+)$')
D2_NODE = re.compile(r'^(\w+):\s*"([^"]*)"\s*(?:\{\s*shape:\s*(\w+)\s*\})?$')
D2_EDGE = re.compile(r'^(\w+)\s*->\s*(\w+)(?::\s*"([^"]*)")?$')
RENDER = re.compile(r"^# render: d2 --layout=elk (\S+\.d2) (\S+\.svg)$")
ARCHITECTURE_MD, ARCHITECTURE_D2 = "docs/ARCHITECTURE.md", "docs/architecture.d2"

Nodes = dict[str, tuple[str, str]]
Edges = set[tuple[str, str, str]]
ARROW = re.compile("-->|─>|→")
COMMAND = ("#", "$", "python", "make", "git", "sudo", "systemctl", "journalctl", "cd ",
           "tcpdump", "install", "cat ", "grep", "dpkg", "apt", "shasum", "sha256sum")


def problems_in(rel: str, text: str) -> list[str]:
    found = []
    for m in BLOCK.finditer(text):
        language, body = m.group(1), m.group(2)
        first = text.count("\n", 0, m.start()) + 2
        for offset, line in enumerate(body.splitlines()):
            stripped = line.strip()
            if language == "mermaid":
                if ";" in stripped and not stripped.startswith("%%"):
                    found.append(f"{rel}:{first + offset}: semicolon in a Mermaid statement")
            elif stripped and not stripped.startswith(COMMAND) and ARROW.search(stripped):
                found.append(f"{rel}:{first + offset}: looks like a diagram drawn in ASCII; "
                             "diagrams are Mermaid or D2")
                break
    return found


def mermaid_graph(block: str) -> tuple[Nodes, Edges, list[str]]:
    """Nodes as id -> (label, shape), edges as (from, to, label), and unread lines."""
    nodes: Nodes = {}
    edges: Edges = set()
    unread = []
    for raw in block.splitlines()[1:]:
        line = raw.strip()
        if not line or line.startswith("%%"):
            continue
        for m in MERMAID_NODE.finditer(line):
            box = m.group(2) is not None
            label = m.group(2) if box else m.group(3)
            nodes[m.group(1)] = (label, "rectangle" if box else "diamond")
        bare = MERMAID_NODE.sub(r"\1", line)
        edge = MERMAID_EDGE.match(bare)
        if edge:
            edges.add((edge.group(1), edge.group(3), edge.group(2) or ""))
        elif not re.fullmatch(r"\w+", bare):
            unread.append(line)
    return nodes, edges, unread


def d2_graph(text: str) -> tuple[Nodes, Edges, list[int]]:
    """The same shapes from a D2 source, and the numbers of the lines not read."""
    nodes: Nodes = {}
    edges: Edges = set()
    unread = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("direction:"):
            continue
        edge = D2_EDGE.match(line)
        node = D2_NODE.match(line)
        if edge:
            edges.add((edge.group(1), edge.group(2), edge.group(3) or ""))
        elif node:
            nodes[node.group(1)] = (node.group(2), node.group(3) or "rectangle")
        else:
            unread.append(number)
    return nodes, edges, unread


def d2_problems(texts: dict[str, str]) -> tuple[list[str], int]:
    """Every D2 file starts with its render line; the architecture copies agree."""
    problems = []
    sources = sorted(rel for rel in texts if rel.endswith(".d2"))
    for rel in sources:
        lines = texts[rel].splitlines()
        m = RENDER.match(lines[0]) if lines else None
        if m is None or m.group(1) != rel or m.group(2) != rel[:-3] + ".svg":
            problems.append(f"{rel}:1: the first line is not its render command, "
                            f"'# render: d2 --layout=elk {rel} {rel[:-3]}.svg'")
    if ARCHITECTURE_D2 not in texts or ARCHITECTURE_MD not in texts:
        return problems + [f"{ARCHITECTURE_D2} or {ARCHITECTURE_MD} is missing"], len(sources)
    blocks = re.findall(r"^```mermaid\n(.*?)^```", texts[ARCHITECTURE_MD], re.M | re.S)
    if len(blocks) != 1:
        return problems + [f"{ARCHITECTURE_MD} has {len(blocks)} Mermaid diagrams, not one"], \
            len(sources)
    m_nodes, m_edges, m_unread = mermaid_graph(blocks[0])
    d_nodes, d_edges, d_unread = d2_graph(texts[ARCHITECTURE_D2])
    problems += [f"{ARCHITECTURE_MD}: a Mermaid line this check cannot read: {line}"
                 for line in m_unread]
    problems += [f"{ARCHITECTURE_D2}:{n}: a line this check cannot read" for n in d_unread]
    if not m_nodes or not m_edges:
        problems.append(f"{ARCHITECTURE_MD}: the diagram parsed to nothing; an empty "
                        "comparison is not a pass")
    for node in sorted(set(m_nodes) | set(d_nodes)):
        if m_nodes.get(node) != d_nodes.get(node):
            problems.append(f"node {node}: Mermaid {m_nodes.get(node)}, D2 {d_nodes.get(node)}")
    for a, b, label in sorted(m_edges ^ d_edges):
        where = "Mermaid" if (a, b, label) in m_edges else "D2"
        problems.append(f"edge {a} -> {b} ({label or 'no label'}) only in {where}")
    return problems, len(sources)


def main() -> int:
    texts = read_texts(tracked_files())
    markdown = {rel: t for rel, t in texts.items() if rel.endswith(".md")}
    if not markdown:
        return report("lint-mermaid", ["no markdown to check; an empty check is not a pass"], "")
    problems = [p for rel, text in sorted(markdown.items()) for p in problems_in(rel, text)]
    d2, sources = d2_problems(texts)
    diagrams = sum(len(re.findall(r"^```mermaid$", t, re.M)) for t in markdown.values())
    return report("lint-mermaid", problems + d2,
                  f"{diagrams} Mermaid diagrams in {len(markdown)} documents and {sources} "
                  "D2 source agreeing with the architecture diagram, no ASCII diagram")


if __name__ == "__main__":
    sys.exit(main())
