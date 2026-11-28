# Notes for Claude sessions working in sfgeo

## Pushing and releasing

A Claude session does not push to `main` here, creates no tags and merges no pull requests. It hands over a branch with a pull request, or, when it cannot push, a git bundle or a patch against the current `origin/main`, with the commands that apply it. The owner merges and tags as [docs/RELEASING.md](docs/RELEASING.md) says. The version in the handover is a proposal; the owner sets it when he tags.

This rule belongs to this repository. Other repositories set their own.

Why: a release here is a tag on the merge commit, cut in three separate blocks so that a tag cannot land on the wrong commit, and a push from a session skips them. In the owner's site repository, two releases pushed from sessions in November 2026 reached `main` with no tag `[reported]`.

## What a session leaves alone

- **`sfgeo.py`.** It is byte for byte the file that produced the published numbers, and README pins its hash. A change to the counter is a new version of sfgeo: wanted since D12 in docs/DECISIONS.md, started only when the owner asks for it, and released as docs/RELEASING.md says.
- **The directives of `systemd/sfgeo.service`,** pinned by their hash in the same way. The header comment may change.
- **`trend/data/`,** the export the published trend result ran on. A new export goes beside it.

## What every change carries

- `make verify` green before the handover, with the tools of `requirements-dev.txt`. Outside the owner's Mac the denylist is missing and `tests/lint_disclosure.py` checks the generic patterns only; the handover says so.
- A defect found in the work goes into the log of [docs/METHODOLOGY.md](docs/METHODOLOGY.md) in the same change, with its class; an error of the session's own goes under "Errors in the session".
- A sentence added to README about what sfgeo does gets its check in `tests/lint_claims.py`.
- Text follows [docs/WRITING.md](docs/WRITING.md): English, no em-dash, labels on load-bearing claims outside README.

## Names

No file or commit here names anything of the owner's lab: hosts, the machine a session runs on, addresses, index names, home paths, or private people. `tests/lint_disclosure.py` checks files and commit identities. Session commits are authored as `Claude <noreply@anthropic.com>`.
