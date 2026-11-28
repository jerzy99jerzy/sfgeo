# Contributing

sfgeo is maintained by one person and its code is public so that anyone can check it. Issues and pull requests are welcome. A way for sfgeo to write, keep or send an address is reported privately, as [SECURITY.md](SECURITY.md) says.

## The rule the rest serves

An address must never reach a disk, a log line, a third party or a crash dump, and nothing sfgeo writes may be small and precise enough to point at one person by itself (README, "Why nothing is left"). A change that touches the path an address travels needs an argument in its pull request beside the code.

## Invariants

- **`sfgeo.py` stays the deployed file.** Its hash is pinned in README and checked on every run, because it is the file behind the published numbers. A change to it is a new version of sfgeo, released as [docs/RELEASING.md](docs/RELEASING.md) says. Documentation, tests and tools change around it.
- **Standard library only** in `sfgeo.py`, `trend/trend.py`, the tests and the tools; `tests/lint_claims.py` checks every import. The packages in `requirements-dev.txt` run the gate and are imported by nothing here.
- **A new output field goes into the privacy test's known fields and README's field table in the same commit.** The privacy test refuses any field it does not know, which stops a new field from carrying an address past its search. `tests/lint_claims.py` fails until code, test and README agree.
- **A claim in README is checked.** A sentence about what sfgeo does gets a check in `tests/lint_claims.py`, or a test that `CLAIM_TESTS` there names, in the same commit.
- **A guarantee is guarded by a check that has been seen failing.** A new guarantee gets a mutant in `tools/mutation.py`, and every check named for it has to fail under it.
- **Fixtures use addresses that belong to nobody.** The documentation blocks of RFC 5737 for public sources, and private addresses outside any real network for private ones. A realistic address on a public page is an identifier whether or not it routes (docs/METHODOLOGY.md, F7).
- **Nothing names the owner's lab:** host names, internal addresses, index names, home paths, private people. `tests/lint_disclosure.py` checks every file and every commit; on CI it needs the repository secret `HBCC_DENYLIST`, for Actions and for Dependabot.

## The gate

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --no-deps -r requirements-dev.txt
make verify PY=.venv/bin/python
```

`make verify` is the only gate, and CI runs nothing else, on Python 3.11 to 3.15. It takes about a minute, two thirds of it the mutation probe `[measured: 51 to 55 seconds on each of the five, 2026-11-29]`. It runs, cheapest first:

| target | fails when |
|---|---|
| `hygiene` | a patch file or a developer path is tracked, or the changelog disagrees with `VERSION` or the tags |
| `disclosure` | a file or a commit names the owner's lab, or holds an address, a MAC or a credential's shape |
| `prose` | an em-dash, a label outside the closed set, or a document over its contrast ceiling |
| `claims` | a claim in README no longer matches the code, the unit, the workflow or the data |
| `layout` | README's map of the repository and the tree disagree |
| `mermaid` | a diagram would not render on GitHub, is drawn in ASCII, or its D2 copy draws another graph |
| `lint` | `ruff` or `mypy` finds a problem |
| `coverage` | a test fails, no test runs, or coverage falls below the floor in `pyproject.toml` |
| `mutation` | a mutant of `sfgeo.py` or the unit survives a check named for it |

`make test` runs the suite alone and needs nothing but Python.

## Branches, versions, commits

- **One branch per change,** named for what it changes: `fix/`, `feat/`, `docs/`, `chore/`.
- **Versions have four parts** ([CHANGELOG.md](CHANGELOG.md)): the first three are `sfgeo.py`'s `VERSION`, the fourth counts releases that leave `sfgeo.py` as it is.
- **The changelog entry names the defect, not the change,** and its heading gives the version, the date and its kinds: `feature`, `fix`, `fix-notable`, `security`, `docs`, `internal`, `retire`.
- **A commit subject is one sentence;** a release commit starts with its version. Stage files by name.
- **Merge with squash,** one commit per release with its changelog entry (ENGINEERING.md, section 2).

## Pull requests

The template is the self-review checklist; each of its lines comes from a defect this repository or its owner's others shipped. Tags are cut as [docs/RELEASING.md](docs/RELEASING.md) says.

## Writing

How README, the documents, the changelog and commit messages are written: [docs/WRITING.md](docs/WRITING.md).
