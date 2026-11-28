# Writing

How text is written in this repository: README, the documents in `docs/`, the changelog, commit messages and pull requests. The rules come from the owner's passes on his published texts, recorded each time a rule changed a text that was correct and still said nothing. The thread through all of them: prose carries a claim and the reasoning behind it, and the procedure lives in the code blocks. Everything here is in English.

`tests/lint_prose.py` enforces the parts a machine can check: no em-dash, labels from the closed set below, and a ceiling on contrast markers per document.

## Two registers

**README.md** is read by people arriving from the articles. Like the articles, it carries certainty in the grammar of the sentence ("the hash matched on 16 November"), and has no labels. Every claim it makes about sfgeo is checked by `tests/lint_claims.py` or pinned by a test named there.

**Everything else** labels its load-bearing claims, because a maintainer needs to know what to run again:

| label | means |
|---|---|
| `[measured]` | read from the code, a file, a probe or a command, without interpretation |
| `[reported]` | supplied by someone else or by an earlier record: an article, a handover, the owner's lab notes, a vendor |
| `[inference]` | derived from what was measured or reported |
| `[speculation]` | uncertain, carried rather than resolved |
| `[estimate]` | a size or a distance worked out, not counted |
| `[to verify]` | stated so that someone checks it, with where |

What a label rests on follows a colon: `[measured: coverage with child processes followed, 2026-11-28]`. A claim built from several inherits the weakest of their labels. A fact from a handover, a note or an earlier session is `[reported]` until it has been read at its source.

## Numbers and facts

- **A number comes from a command, and the command stands beside it.** A count, a span or an ordinal is measured, not recalled; a figure spelled in words is no exception.
- **Run it again on the day the text goes out.** A store that is still receiving data moves after a window closes.
- **A claim that something is absent is searched for before it is written.**
- **A fact changed in one place is changed everywhere it is used in passing.** Search the tree for the old fact before committing.
- **Scope is enumerated from the code.** Where a sentence says "the others", "every" or "all", name them; MECHANISMS.md does this for every write and exit.
- **Round down,** and state a small sample's size with its direction.
- **Put a measurement beside the figure it tests, and keep both.**

## Structure and density

- **Open with the claim the reader leaves with.**
- **Say it once.** Cut a sentence that repeats the one before it in other words.
- **Do not explain what the intended reader already knows,** and do not announce a structure the text already shows.
- **Short sentences.** Split a sentence with three clauses. A strong sentence ends at a full stop, and its elaboration follows in the next one.
- **No stacked alternatives, and no trailing qualifier** that takes back what the sentence said. An exception that bounds a claim is precision; state it firmly.
- **The changelog names the defect, not the change.** "Fixed the window" says nothing; "the first window after a start was reported as whole" tells a reader what to check in their own code.
- **A commit subject is one sentence.** A release commit starts with its version.

## Three patterns that read as generated

None of them is wrong in one sentence. Their frequency is the signal: the same move at the end of every other paragraph.

1. **"Not X, but Y."** Also "X, not Y", "rather than", "instead of", "neither A nor B". Ask whether anyone held X. If X was invented to be knocked down, state Y. A contrast between two technical claims ("dropped, not wiped") is precision and stays; `tests/lint_prose.py` holds each document to its count.
2. **The aphorism at the end of a paragraph.** Delete the last sentence: if the paragraph loses no number, name or claim, the sentence was a summary for quoting. End on the last fact.
3. **Lists of three** that exist for rhythm. Keep three where the material has three.

## Sources, names and pictures

- **Link a tool or a product at its first mention,** and link the source of every claim a reader cannot check in the text.
- **Nothing names the owner's lab.** No host names, internal addresses, index names, home paths or private people. Examples use documentation addresses (RFC 5737); `tests/lint_disclosure.py` checks every file and commit.
- **Diagrams are Mermaid** here, because GitHub renders Mermaid and not D2. A diagram that lives outside GitHub may be D2, kept as a `.d2` source beside its rendered SVG, with the render command on the source's first line. `tests/lint_mermaid.py` fails on a diagram drawn in ASCII.
- **An image's alt text and caption** go through the same rigour pass as the prose.

## Passes before a text is handed over

1. **Rigour.** Separate a claim from an inference, and look for a sentence pushed past its evidence, a wrong attribution, and a figure from a small sample promoted to a rule.
2. **De-padding.** Restatements, the obvious, announced structure. Repeat this pass after inserting a paragraph, because a repetition is made by the insertion.
3. **Sound.** Search for the markers of pattern 1, apply the deletion test to the end of every paragraph, and run `make prose`.
