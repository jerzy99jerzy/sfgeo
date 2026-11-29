# Releasing

How a change reaches `main`, gets its tag, and, when it changes the counter, reaches the box. For branches, versions and commits, see [CONTRIBUTING.md](../CONTRIBUTING.md). Two rules run through every step:

- **A check and the action it guards are separate steps.** The command that shows what a tag would land on is never in the same block as the command that creates it.
- **An action names the value it expects.** "The subject must read `0.1.2.1`, otherwise stop" is a control; "copy the hash from above" is not.

## A repository release

The fourth part of the version moves; `sfgeo.py` does not.

1. On a branch, `make verify` green on the owner's Mac, where the denylist is.
2. The changelog entry at the top of `CHANGELOG.md`, its heading `## 0.1.2.1, 2026-11-29 (docs, internal)` in that form; `tests/lint_hygiene.py` checks it.
3. A pull request. CI green on every Python of the matrix, and the diff read once in the pull request's Files changed view, with the checklist of `.github/pull_request_template.md`.
4. Merge with squash: one commit per release, with its changelog entry.
5. Tag on `main`, in three blocks. First, sync and read the commit to be tagged:

   ```sh
   git switch main
   git pull --ff-only origin main
   git show --stat --format='%H%n%s' HEAD
   ```

   The subject has to start with the version being released, and the stat has to list `CHANGELOG.md`. Otherwise, stop. Then confirm the full hash by its subject, typing the hash from the output above:

   ```sh
   git show --no-patch --format='%s' 0123456789abcdef0123456789abcdef01234567
   ```

   Then tag that literal hash, and push the tag by name:

   ```sh
   git tag -a v0.1.2.1 0123456789abcdef0123456789abcdef01234567 -m "v0.1.2.1: what this release delivers"
   git push origin v0.1.2.1
   ```

   No `$(git rev-parse HEAD)` and no variable carried from an earlier block: in another of the owner's repositories both have tagged the wrong commit `[reported]`. Never `git push --tags`, and never move a published tag (ENGINEERING.md, section 7).
6. CI runs on the tag, and `tests/lint_hygiene.py` fails it if the tag does not name the newest changelog entry. On every later run it also fails if an older entry has no tag and no note saying why.

## A release of the counter

A change to `sfgeo.py` is a new version of sfgeo, and the published numbers stay tied to the version that produced them.

1. **Version.** `VERSION` in `sfgeo.py` moves: the third part for a fix, the second for a new capability. The changelog heading starts with the new `VERSION` and ends in `.0`.
2. **README.** "The version behind the published numbers" keeps naming 0.1.2 and its hash, and the README says which version runs now. `tests/lint_claims.py` pins the hash of the working file today; with the first change to `sfgeo.py` its `pins` check moves to the file at tag `v0.1.2`, read with `git show`.
3. **The gate.** `make verify`, the mutation probe included. A mutant whose text no longer occurs once in `sfgeo.py` stops the probe; update the mutant, and keep a mutant for every guarantee.
4. **The deployment's own copy.** The owner's lab keeps a copy of `sfgeo.py` beside its deployment files `[reported]`. The change goes to both, and the privacy test passes against the file that will be installed.
5. **Install, chained to the hash.** The expected hash comes from the release, never from the file being installed: on 28 October 2026 a check that only printed a hash let the previous version through (docs/METHODOLOGY.md, F5). With the hash of the tagged file in hand, the install on the box runs only if `sha256sum -c` passes:

   ```sh
   echo "cb11a2694ceaa06535206e9055dfcbe903afa6c08afd645702e5e83041092723  sfgeo.py" | sha256sum -c && sudo install -D -m 0644 sfgeo.py /usr/local/lib/sfgeo/sfgeo.py && sudo systemctl restart sfgeo.service
   ```

   The hash above is 0.1.2's; a new version brings its own.
6. **Proof on the box, by content.** The installed file's hash, read on the box, equals the tag's, and the start line in the journal names the new version:

   ```sh
   sha256sum /usr/local/lib/sfgeo/sfgeo.py
   journalctl -u sfgeo -o cat | grep '"event":"start"' | tail -n 1
   ```

   A version string alone does not prove the code changed (ENGINEERING.md, section 7).
