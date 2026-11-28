# Changelog

A version has four parts. The first three are `sfgeo.py`'s own `VERSION`. The fourth counts releases of this repository that leave `sfgeo.py` as it is: documentation, tests and tooling. A release is an annotated tag, `v` followed by the version, on the commit that carries its entry. Each heading gives the version, the date and the kinds of change; [`tests/lint_hygiene.py`](tests/lint_hygiene.py) checks that the newest heading matches `VERSION`, that every older one names its tag or says it has none, and that every tag has an entry.

## 0.1.2.1, 2026-11-29 (docs, internal)

`sfgeo.py` is unchanged: still 0.1.2, the file behind the published numbers, with the same hash. This release checks whether the repository's claims hold, and adds the gate that keeps checking them.

- The privacy rule's tests had never been seen failing. `tools/mutation.py` breaks each guarantee in a copy of the code, 18 mutants of `sfgeo.py` and its unit, and requires every check named for a mutant to fail; all 18 are killed ([docs/METHODOLOGY.md](docs/METHODOLOGY.md), F14).
- No test ran the production capture path. The four lines that start tcpdump with its standard error sent to `/dev/null` were the only part of `sfgeo.py` no test executed, measured with coverage following child processes. `tests/test_capture.py` runs them with a fake tcpdump that writes addresses to its own standard error (F9).
- README published the hash of the unit's directives, and CI checked only the hash of `sfgeo.py`. Both are checked now, with the rest of README's claims about the code, the unit, the workflow and the data, by `tests/lint_claims.py` (F10).
- README said the tests run in CI "on every push"; the workflow runs on pushes to `main`, on tags and on pull requests, and the sentence now says so (F11). The field table lacked `v` (F12).
- On Python 3.11, `unittest discover` passes a suite with no tests in it. `tools/run_tests.py` refuses such a run (F13).
- CI ran a list of steps of its own. It runs `make verify` and nothing else, on Python 3.11 to 3.15, with the gate's tools pinned by hash in `requirements-dev.txt`. It fetches the whole history, so that the changelog can be checked against the tags and every commit's identity against the disclosure rules, and it needs the repository secret `HBCC_DENYLIST`.
- `trend/trend.py` and the tests restyled for `ruff` and `mypy` with no change in behaviour: the trend script prints the same bytes, and the privacy test builds the same input for a given seed.
- The documents of the owner's engineering standard: ENGINEERING.md, CONTRIBUTING.md, TODO.md, NOTICE and CLAUDE.md, and in `docs/` the architecture, the mechanisms, the threat model, the methodology with the defect log, the decisions, the release criteria, releasing and writing.
- One SIGTERM run of the privacy test failed once under Python 3.11 and has passed in every run since; its cause is open (F15, [TODO](TODO.md) T12).
- The owner decided TODO T2: sfgeo stays the reference at tag `v0.1.2` and becomes a tool for other proxy operators too, every change to `sfgeo.py` a new version ([docs/DECISIONS.md](docs/DECISIONS.md), D12; [docs/MVP.md](docs/MVP.md)).
- The architecture diagram in D2 as well, [`docs/architecture.d2`](docs/architecture.d2), with its render command on the first line. `tests/lint_mermaid.py` fails when it and the Mermaid diagram stop drawing the same graph. The SVG waits for a machine that can run D2 (T13).

## Repository, 2026-11-19 (tag v0.1.2)

- Published: `sfgeo.py` 0.1.2 as deployed, its systemd unit, the privacy invariant test and unit tests, and the trend test from part three of *Snowflake on a Raspberry Pi* with the daily numbers it ran on.

## 0.1.2, 2026-10-28 (deployed; published at tag v0.1.2)

- Catches SIGTERM and writes the window in progress, marked `partial`, before it exits. Before this, `systemctl restart` lost that window.

## 0.1.1, 2026-10-28 (deployed before this repository existed; no tag)

- Each line carries `covered_s`, how many seconds of its window the process saw, and `partial` when that is less than the whole window. Before this, the first window after a start was silently undercounted.

## 0.1.0, 2026-10-28 (deployed before this repository existed; no tag)

- First version: counts per country from inbound STUN packets in 15-minute windows, addresses held in memory only, a daily key for the 24-bit hashes.
