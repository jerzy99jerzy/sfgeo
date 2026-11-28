# Threat model

Adversaries against sfgeo itself: who would want its output to say more than it should, or something other than what happened, and what stands in the way. Snowflake's own threat model, what a proxy operator can see and what a hostile one could do with that seat, is the subject of [part two of the series](https://www.handsomeboyscomputer.club/log/snowflake-on-a-pi-2/) and is not repeated here. Mechanisms are in [MECHANISMS.md](MECHANISMS.md); labels follow [WRITING.md](WRITING.md).

## What is worth taking

| asset | where it lives | for how long |
|---|---|---|
| a client's address | the process's memory, while one packet is handled, and freed memory until Python reuses it | under a second, then unreferenced |
| the day's key and the table of 24-bit hashes | the process's memory | the key a day at most; a hash 10 to 25 minutes after its address's last packet |
| counts per country per window | the journal; the owner's log collector, which receives the journal's lines | as long as each store keeps them |
| the published numbers | the articles, and the daily data in [`trend/data/`](../trend/data/) | for good |
| the code behind them | `sfgeo.py` here, pinned by its SHA-256 in README and at tag `v0.1.2` | for good |

## T1. Someone who wants the list of users

A censor that learns who used a proxy learns who reached for Tor. The rule sfgeo is built around is that nothing it leaves behind can produce that list (README, "Why nothing is left").

- **What stands in the way.** No address and no hash reaches stdout, stderr, the disk or the network; errors print their type only, and tcpdump's messages go to `/dev/null`; the unit forbids core files (`LimitCORE=0`). The privacy test and the capture test check these properties on every run, and `tools/mutation.py` breaks them one at a time in a copy of the code to show that those tests fail when they should `[measured: make verify, 2026-11-28]`.
- **What is outside it.** Whoever can read the process's memory while it runs, which is root on the box, can read the key, the table and freed addresses. Root can also run the capture directly, so sfgeo adds nothing that such an adversary lacks `[reported: part two]`. After a key is gone, nothing links a count to an address.

## T2. Someone who reads the counts

The window lines carry no address, but they carry small numbers: a country with one arrival in one fifteen-minute window.

- **What such a line can do.** Joined with outside knowledge of when someone connected, a count of one confirms that an arrival came from that country in that window. It does not say from which address `[inference]`. It adds little for a censor that watches its own network, which already sees its citizen reach the proxy's address at that time `[reported: part two]`.
- **What stands in the way.** The journal is readable on the box by root and by the journal's reader groups `[to verify: on the box]`. Published figures cover a day or more: part two published one day's totals, part three daily series and totals for its whole period, and [`trend/data/`](../trend/data/) holds three daily series, nothing finer `[measured: tests/lint_claims.py checks that every row is a day]`.
- **What is open.** The owner's log collector keeps the fifteen-minute lines. Part two named coarsening them to hourly there, and keeping the fine view on the box alone, as the next change `[reported: part two, 30 October 2026]`; [TODO](../TODO.md) carries it as T1.

## T3. Someone who benefits from the counts being wrong

A party that wants a country to look larger or smaller among Snowflake's users.

- **Forged arrivals.** sfgeo counts the source of any inbound UDP packet to the proxy's ports that carries the STUN cookie. It does not check that the packet is a valid binding request, and it does not check that the proxy answered it `[measured: the filter and State.packet]`. A sender that can reach those ports with forged source addresses can add arrivals to the countries those addresses belong to, one per address per ten minutes of silence.
- **Whether a forged packet can reach the ports** depends on the network in front of the proxy. The deployed box sits behind a restricted NAT and carrier-grade NAT `[reported: parts two and three]`, which pass an inbound packet only from an address the proxy has already sent to `[inference: restricted NAT filtering]`; a forged source is dropped before the box. On a proxy with a public address or forwarded ports, the same packets arrive.
- **How a forgery would show.** The hour-by-hour comparison in part two, new arrivals against the proxy's own completed connections, came to 1.21 over a day `[reported: part two, 29 October 2026]`. A forged surge raises arrivals and leaves connections where they are.
- **The GeoIP file decides the country.** sfgeo measures the lookup; the mapping is Tor's file, converted from IPFire's location data according to its header `[reported: part two]`. Which version of the file produced the published numbers is recorded only as its range count, 397,660 `[reported: part two]`; [TODO](../TODO.md) T3 is to record the package version and the file's hash.

## T4. Hostile input to the run itself

- **tcpdump parses packets from the internet.** The kernel filter passes it only the matches, and of each it prints only the addresses, the ports and the length `[measured: the flags in MECHANISMS 1]`. A flaw in tcpdump's IPv4 or UDP dissector would still be reachable by any matching packet `[inference]`. It runs as a dynamic user with `CAP_NET_RAW` alone, inside the unit's sandbox `[measured: the unit]`.
- **sfgeo parses tcpdump's text.** A line of any shape, length or byte content ends as a count, a parse error or a non-public packet, and never raises out of the loop; the privacy test feeds broken, truncated, 4,096-character and non-UTF-8 lines `[measured: tests/test_privacy.py]`. In production a non-UTF-8 byte would end the process instead (MECHANISMS 6), and systemd would restart it with a new key, which counts an address seen on both sides twice. tcpdump's `-q` lines are ASCII `[inference]`.
- **Memory.** The table grows with the distinct addresses of the last 10 to 25 minutes. `MemoryMax=64M` caps the service where the kernel enforces it `[reported: part two, enabled on the Pi on 28 October]`. A flood of forged sources, where one can arrive, would end in a restart at a few hundred thousand distinct addresses `[estimate: a table entry took 113 bytes under 64-bit Python 3.13, measured with tracemalloc on 2026-11-28; the Pi's 32-bit build needs less]`.

## T5. The delivery chain of the code

- **The published version.** README pins `sfgeo.py` by SHA-256 and names tag `v0.1.2`; the gate fails if the file changes `[measured: tests/lint_claims.py]`. The hash matched the deployed file on the Pi on 16 November `[reported: README]`. Someone with write access to this repository could change the file and the README together; the articles link to the repository and do not print the hash `[measured: the published texts, 2026-11-28]`. Signed tags would put a second anchor outside the repository ([TODO](../TODO.md) T6).
- **CI.** Actions are pinned by commit, the checkout keeps no credentials and the token is read-only; the gate's tools are pinned by hash in `requirements-dev.txt` and installed with `--require-hashes` `[measured: .github/workflows/test.yml]`. Dependabot proposes updates to both.
- **Deployment.** An install is chained to the hash check: `echo "<hash>  sfgeo.py" | sha256sum -c && install ...`. The rule dates from a reinstall that ran the previous version, because the check only printed a hash for a person to compare `[reported: the owner's lab notes, 28 October 2026]`. [RELEASING.md](RELEASING.md) has the steps.
