# Methodology

What sfgeo's counts can be used to claim, and the log of defects found in it so far. Labels follow [WRITING.md](WRITING.md).

## 1. What a count says

- **An arrival is an address.** It is a public IPv4 address that sent a STUN connectivity check to the proxy for the first time in the process's life, or again after more than ten minutes of silence. Many users behind one carrier-grade NAT address count once, a user who reconnects within ten minutes counts once, and a user on a VPN counts in the VPN's country (README, "How it counts").
- **The country is the GeoIP file's.** It is the country Tor's file assigns to the address's network `[reported: part two, the file's header names IPFire's location data]`. Tor's own country graphs show the same kind of error. In January 2026 the United States curve fell and recovered together with an Internet shutdown in Iran, which Tor's operators read as Iranian clients placed in the United States `[reported: part two, the Snowflake operations update of January 2026]`.
- **Arrivals and connections measure different things.** The proxy counts a connection when it ends, sfgeo counts an address when it arrives. Per hour the two moved together on 29 October 2026, with 193 arrivals against 160 completed connections over the day, a ratio of 1.21 and a correlation of 0.89 `[reported: part two]`. About one arrival in six never became a completed connection. Part two reads that as clients that give up after the connectivity check, which the two counters cannot confirm `[reported: part two]`.
- **A restart counts some addresses twice** (MECHANISMS 3). Comparisons in the series leave partial windows out `[reported: part two]`.
- **One proxy is not Snowflake.** Snowflake's broker sends a proxy behind a restrictive NAT only the users whose connections can reach it `[reported: part three]`, so the countries one such proxy sees describe its own users `[inference]`.
- **Eighteen days make a candidate.** In part three, Russia's share of arrivals is the only one of six daily series that still looks like a trend after Holm's correction. Part three calls it no more than a candidate, because eighteen days are too few `[reported: part three]`. [`tests/test_trend.py`](../tests/test_trend.py) pins that result to the data in [`trend/data/`](../trend/data/).

## 2. Defect log

Each entry says what the defect was, why it survived and what changed, and ends with its class. Entries from before this repository existed come from the owner's lab notes and are `[reported]`; entries found with this repository's tools are `[measured]`.

**F1. The first window after a start was reported as whole** (0.1.0). Windows are aligned to the clock, so a process started at 23:24:45 reported the window labelled 23:15 as if it had seen all of it, and every restart undercounted that window `[reported]`. It survived because no test started a process in the middle of a window; the first line in production showed it. 0.1.1 added `covered_s` and `partial`. Class: a proxy read as the state, the window's label read as its coverage.

**F2. A restart lost the window in progress** (0.1.1). Python dies on SIGTERM by default, so `systemctl restart` ended the process before it wrote its last window `[reported]`. It survived because the stop path was in no test; the next restart showed it. 0.1.2 catches SIGTERM and writes the window, and `test_sigterm_mid_window` pins it. Class: a check that never ran.

**F3. Six steps of the design rested on claims nobody had read from the machine** (design, 28 October 2026). A `-metrics` flag the installed proxy does not have; `ss` showing each client as a peer; a journal believed volatile; `tor-geoipdb` installable on its own; `inet_aton` as the parser, which pads `1.2.3` into `1.2.0.3`; and two figures from a quick reading `[reported]`. Each fell to one reading (`-help`, `ss`, an earlier record, `apt-cache show`, a test, a recomputation) before it reached a running service or a published text. Class: a fact carried instead of read.

**F4. A memory limit was stored and not enforced** (28 October 2026). The unit's `MemoryMax=64M` was accepted and printed back by systemd, while the kernel had no memory controller: `cgroup_disable=memory` is added to the command line before boot `[reported]`. The controller was switched on with `cgroup_enable=memory cgroup_memory=1`; README gives the check. Class: a proxy read as the state, a setting read as its enforcement.

**F5. A reinstall ran the previous version** (28 October 2026). The hash check before an install printed the hash of 0.1.1 for a person to compare, and the install on the next line ran anyway `[reported]`. Installs are now chained to the check, `sha256sum -c && install` ([RELEASING.md](RELEASING.md)). Class: shell and paste mechanics.

**F6. The trend test first ran on rounded shares** (19 November 2026). The export's share columns round to 0.1 points, which tied two pairs of days; Iran's share came out at S = 57 and p = 0.034, where the counts give S = 55 and p = 0.041 `[reported]`. Russia's share and every figure the article quotes were unaffected. `trend/trend.py` recomputes every share from the counts, and the test pins the result. Class: a proxy read as the state, a display column read as the data.

**F7. A test and the unit's header named the lab** (19 November 2026). A unit test took the Pi's address in the lab as its private sample, and the deployed unit's header comment named the host. The identifier scan before the first commit found both, and neither was committed `[reported]`. Fixtures use documentation addresses or made-up private ones, and `tests/lint_disclosure.py` now runs the scan in the gate. Class: output that carries more than it should.

**F8. A privacy run planned a crash that Python's stdin does not produce** (19 November 2026). Fed bytes that are not UTF-8, sfgeo was expected to die through its hook; Python reads stdin with `surrogateescape`, so the bytes arrived as text, while the production pipe decodes strictly `[reported]`. The hooks are tested directly, and that run accepts either outcome. Class: a check that ran outside the production context.

**F9. No test ran the production capture path** (found for 0.1.2.1). Four lines of `sfgeo.py`, the `Popen` that starts tcpdump with its standard error sent to `/dev/null`, were the only ones no test executed `[measured: coverage with child processes followed, 2026-11-28]`. Every test feeds sfgeo through `--stdin`, and coverage had never been measured. `tests/test_capture.py` runs that path with a fake tcpdump that writes addresses to its own stderr. Class: a check that ran outside the production context.

**F10. A published hash had no check** (found for 0.1.2.1). README gave the hash of the unit's directives beside the hash of `sfgeo.py`, and CI checked only the second `[measured: the workflow at tag v0.1.2]`. `tests/lint_claims.py` checks both. Class: a claim without a reader.

**F11. README said CI runs on every push** (found for 0.1.2.1). The workflow ran on pushes to `main`, on tags and on pull requests `[measured: the workflow at tag v0.1.2]`. The sentence now says so, and `tests/lint_claims.py` checks it against the workflow. Class: output that carries more than it should.

**F12. A field was missing from README's table** (found for 0.1.2.1). Every line carries `v`, and the privacy test knew it, but the field table did not `[measured: the first run of tests/lint_claims.py]`. Class: a claim without a reader.

**F13. An empty suite passed on the oldest supported Python** (found for 0.1.2.1). On 3.11 `unittest discover` exits 0 when it finds no test at all `[measured: an empty directory, 2026-11-28]`. `tools/run_tests.py` refuses a run with no tests. Class: absence read as success.

**F14. The privacy test had never been seen failing** (found for 0.1.2.1). Every check of the privacy rule had passed since the first commit, and none had been run against a sfgeo broken on purpose `[measured: no such run existed at tag v0.1.2]`. `tools/mutation.py` breaks each guarantee in a copy of the code; every mutant is killed by every check named for it. Class: a check that never ran, in the direction that matters.

**F15. One SIGTERM run of the privacy test failed, and its cause is not known** (found for 0.1.2.1). In the first run of `make verify` under Python 3.11, on 2026-11-28, the mutation probe's baseline reported `test_sigterm_mid_window` failing on the unmutated copy. The same test then passed in every one of 235 runs under 3.11: alone, six or eight at a time, and in a copy that sent SIGTERM with no wait after the last line `[measured: 2026-11-28 and 29]`. One failure in 236 runs is about 0.4%, and with each CI run executing the test about ten times, about one CI run in twenty-five could fail on it `[estimate]`. The probe kept no output of the failing run, so the assertion that failed is unknown; it now prints the end of a failing check's output. Open as TODO T12. Class: a check whose failure left no evidence.

### Errors in the session that built the gate

ENGINEERING.md, section 10, asks for the assistant's errors beside the repository's. Seven, all caught before the gate was handed over:

- The mutation probe first ran its checks with `python -I`, which since Python 3.11 also keeps the script's directory off `sys.path`; every check failed on the unmutated copy, and the baseline run that exists for this stopped the probe.
- The first check of the non-public ranges required that none be global; Python's `ipaddress` calls `224.0.0.0/4` global, because the special-purpose registry it follows does not list multicast.
- `strict = true` in a mypy override section turned every strict flag on for every module, `sfgeo.py` included; the flags are now listed one by one.
- The first link check took CIDR blocks in code spans for paths and did not resolve `../`.
- The disclosure check stopped with a traceback on a denylist entry that is not a valid regular expression. It failed closed and printed no entry, but gave no reason. It now names the entry by its number. The gap showed when the check was compared with the site's gate, which reads the same denylist.
- The disclosure check did not accept `noreply@github.com`, the committer GitHub gives every merge made in its web interface, every Dependabot commit and the merge that CI tests for a pull request. The first CI run of the branch would have failed on it, and so would every run after a merge in the web interface `[measured: the open Dependabot pull requests, fetched into a clone, 2026-11-29]`. Locally the check had only ever seen commits made with git.
- The first bundle of this release was built before the commit's last amendment and carried the commit before it. The onboarding probe fetched the bundle into a fresh clone of the repository and compared the branch head with the commit, and found the older one `[measured: 2026-11-29]`.

The first four belong to the class of F3, with a tool's behaviour as the fact taken from memory, and the first run of each check corrected it. The fifth was an input the check had not been written for. The sixth is of the class of F8 and F9, a check that ran outside the production context. The seventh is F3's class again, with the state of the branch taken from memory.

### Classes

| class | entries |
|---|---|
| a fact carried instead of read | F3 |
| a proxy read as the state | F1, F4, F6 |
| absence read as success | F13 |
| a check that never ran | F2, F14 |
| a check that ran outside the production context | F8, F9 |
| a claim without a reader | F10, F12 |
| output that carries more than it should | F7, F11 |
| shell and paste mechanics | F5 |
| a check whose failure left no evidence | F15 |
