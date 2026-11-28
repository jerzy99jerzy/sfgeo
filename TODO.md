# TODO

What is not done. Each item has a status and an acceptance test, so that done is not a matter of opinion; which items make a finished product is [docs/MVP.md](docs/MVP.md)'s question. An item that is finished moves to the list at the end, with the release that closed it.

Status: `ready` can be done in this repository now; `blocked-external` waits on a reading or an export that only the owner's deployment can give; `decision` waits on the owner's judgement; `debt` is known and parked.

## T1. The fifteen-minute lines in the owner's log collector
- Status: `debt`
- Part two of the series named coarsening the collector's copy of sfgeo's lines to hourly, with the fifteen-minute view kept on the box alone, as the next change, on 30 October 2026 `[reported: part two]`. It is the one open point of the privacy rule that part two names (docs/THREAT-MODEL.md, T2).
- Acceptance test: a search over the collector returns no sfgeo line finer than an hour older than the period the owner sets, and the change is dated in the article's updates.

## T3. The GeoIP file behind the published numbers
- Status: `blocked-external`
- The published counts depend on the GeoIP file the Pi loaded; the record holds its range count, 397,660, and not its version `[reported: part two]`.
- Acceptance test: README's "The version behind the published numbers" names the `tor-geoipdb` package version and the file's SHA-256, both read on the Pi.

## T4. Sockets per session
- Status: `blocked-external`
- Reading `sock_max` as sessions assumes two sockets per client, which has not been pinned with a single test connection `[reported: part two; listed in part three as still to come]`.
- Acceptance test: one session through a test proxy, its socket count read, and the reading stated in docs/MECHANISMS.md, section 5.

## T5. Part three's full month
- Status: `blocked-external`
- Part three will rerun its searches to 19 November and the trend test on 21 days `[reported: part three]`.
- Acceptance test: the 21-day export committed beside the 18-day one, which stays; `tests/test_trend.py` pins both results, and README names the one each article section uses.

## T6. Signed release tags
- Status: `decision`
- Today the only anchor of the published hash outside this repository is the deployed file on the Pi (docs/THREAT-MODEL.md, T5). The owner publishes a PGP key in his site's `security.txt`.
- Acceptance test: `git tag -v` verifies the release tags against that key, and docs/RELEASING.md signs the tag in its third block.

## T7. An arrival only once the proxy has answered
- Status: `decision`
- sfgeo counts any inbound packet with the STUN cookie, so a forged source counts where forged packets can reach the ports (docs/THREAT-MODEL.md, T3). Counting a source only after the proxy has sent it a STUN response would need a forger to hold the session's ICE credentials `[speculation: not designed or tested]`.
- Acceptance test: a test in which forged inbound checks with no answer produce no arrival, and README's "How it counts" describes the new rule.

## T8. The README followed from zero on a fresh box
- Status: `blocked-external`
- "Running it" has been followed on one box, the Pi it was written on `[reported]`. ENGINEERING.md, section 7, asks for onboarding to be tested.
- Acceptance test: a fresh Debian or Raspberry Pi OS install brought from nothing to a start line in the journal by README's commands alone, every place it stopped fixed in README.

## T9. One line after a long stall
- Status: `debt`
- After a stall longer than a window, sfgeo writes one line, under the first missed window's label, with the counts of the whole stall (docs/MECHANISMS.md, section 5). A fix changes `sfgeo.py`, so it is a new version (docs/DECISIONS.md, D12).
- Acceptance test: a test that misses three boundaries gets three lines, the later two marked as seen for no time, or a single line whose coverage says what it spans.

## T10. Why MIT
- Status: `decision`
- ENGINEERING.md, section 12, asks each repository to say in a paragraph why it has the licence it has. The reason for MIT here is not recorded.
- Acceptance test: the paragraph in NOTICE and an entry in docs/DECISIONS.md.

## T11. Branch protection
- Status: `decision`
- ENGINEERING.md, section 2, makes the gate a property of the forge: a pull request required, the checks of every Python in the matrix required, no force pushes, squash merges.
- Acceptance test: the settings read back with `gh api repos/jerzy99jerzy/sfgeo/branches/main/protection`, and the required check names equal to those CI reports.

## T12. A SIGTERM run of the privacy test that failed once
- Status: `ready`
- `test_sigterm_mid_window` failed once in the mutation probe's baseline under Python 3.11 and passed in the 235 runs after it, with no output kept (docs/METHODOLOGY.md, F15).
- Acceptance test: the cause named from the output of a failing run, which the probe and the suite now print, and fixed with a test that fails without the fix. Until then, a CI failure of this test is re-run once and counted in F15.

## T13. The D2 diagram rendered
- Status: `ready`
- `docs/architecture.d2` holds the architecture diagram in D2, with its render command on the first line. The session that wrote it could not run D2, so no SVG is committed and docs/ARCHITECTURE.md shows the Mermaid version alone `[measured: 2026-11-29]`.
- Acceptance test: the SVG beside the source, made by the command on its first line, docs/ARCHITECTURE.md showing it, and `tests/lint_mermaid.py` checking that every node label of the source appears in the SVG.

## Done

- 0.1.2.1: the gate (`make verify`), the production capture test, the mutation probe, the checks of README against the tree, and the documents of the owner's standard.
- 0.1.2.1: T2, reference, tool, or both. The owner decided both: the reference stays at tag `v0.1.2`, and sfgeo becomes a tool for other operators (docs/DECISIONS.md, D12).
