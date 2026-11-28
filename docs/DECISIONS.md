# Decisions

What was decided, what was turned down, and what would reopen each one (ENGINEERING.md, section 11). The decisions of 28 October 2026 were made with the counter, in the owner's lab, and are recorded there and in [part two of the series](https://www.handsomeboyscomputer.club/log/snowflake-on-a-pi-2/); the entries below carry them here so that the repository can be read without either. Labels follow [WRITING.md](WRITING.md).

## D1. Count from packets, never from the proxy's logs
Date: 2026-10-28. Status: adopted

**Decision.** sfgeo reads the inbound STUN connectivity checks on the proxy's port range with a kernel filter, and the proxy keeps scrubbing addresses from its logs.

**Reasoning.** The obvious way was the proxy's `-unsafe-logging`, with statistics kept in memory. It writes every address before anything can drop it: the proxy logs to stderr, systemd sends stderr to the journal, and a log shipper sends the journal to a collector on another machine `[reported: part two]`. Making that path safe means working against the default at every step, where one mistake in a configuration file undoes all of it. The connectivity check is a packet the proxy never logs, and its source is the address the client reached the proxy from.

**What would change this.** A proxy version that counts countries itself, once its counter is checked for how it treats small numbers (D2).

## D2. Not the proxy's built-in metrics, for the version deployed
Date: 2026-10-28. Status: rejected for snowflake-proxy 2.5.1

**Decision.** sfgeo does not read the proxy's metrics.

**Reasoning.** The packaged 2.5.1 has none. Upstream added a Prometheus endpoint, `-metrics`, in 2.7.0 (October 2023) and a country label on its connection counter in 2.11.0 (early 2025) `[reported: part two, from the Snowflake ChangeLog]`. Building a newer proxy from source for an internet-facing ARMv6 board would give up the distribution's updates, and Raspbian's trixie repository still offers 2.5.1 as its newest `[reported: part three]`.

**What would change this.** A distribution package at 2.11.0 or later on the deployed box. A newer proxy is the route part two recommends taking first; it has not been checked for how its country counter treats small numbers `[reported: part two]`.

## D3. No addresses from `ss` or connection tracking
Date: 2026-10-28. Status: rejected

**Decision.** sfgeo takes no address from the socket table or from conntrack.

**Reasoning.** The proxy's WebRTC sockets are unconnected, so `ss` shows each peer as `0.0.0.0:*`; the number of sockets in the range is kept as a concurrency figure, which needs no address `[reported: part two]`. Connection tracking would see every flow, but during setup the proxy also tries the private and local addresses a client lists in its offer, so much of what it records names no country `[reported: part two]`. The kernel's table would also be one more list of addresses that root can read `[inference]`.

**What would change this.** None foreseen for addresses. The socket count stays as it is until the number of sockets per session is measured (TODO T4).

## D4. Addresses in memory only, as 24 bits of a keyed hash with a daily key
Date: 2026-10-28. Status: adopted

**Decision.** Each address is hashed with HMAC-SHA256 under a random 32-byte key that exists only in memory and changes each day, and the table keeps 24 bits of each hash.

**Reasoning.** The truncation alone protects little: someone holding the key, the table and a list of candidate addresses can hash the candidates. With three million candidates about 0.18 of them land on any one stored value by chance, so a match is a real hit about five times in six `[reported: part two; 3 × 10^6 / 2^24 = 0.18, inference]`. What protects the table is that it and the key exist only in the running process, which root can read and which root could replace with a capture anyway. The 24 bits are wide enough that a hundred hashes collide in about three cases in ten thousand, and a collision only makes a new client look like a returning one `[reported: part two]`.

**What would change this.** A way for the table or the key to leave the process, a crash dump or a swap file on disk among them. On the Pi swap is compressed memory (zram) and the unit forbids core files `[reported: part two]`.

## D5. Fifteen-minute windows in the journal, whole days in publication
Date: 2026-10-28. Status: adopted

**Decision.** sfgeo writes one line per fifteen-minute window. Published figures cover a day or more.

**Reasoning.** Hourly windows were the first proposal and the safer one; the owner chose fifteen minutes, to see the proxy's own rhythm, and accepted the finer grain that a count of one in a small country carries `[reported: the lab's decision record]`. Part two then named coarsening the log collector's copy to hourly, with the fine view kept on the box alone, as the next change `[reported: part two]`.

**What would change this.** A reason to think small cells are being matched against other data `[reported: the lab's decision record]`. The coarsening is open as TODO T1.

## D6. Tor's GeoIP file, read from disk, without the Tor daemon
Date: 2026-10-28. Status: adopted

**Decision.** Countries come from the GeoIP file of Debian's `tor-geoipdb`, extracted with `dpkg-deb -x` and read by sfgeo itself.

**Reasoning.** An online lookup would send every address to a third party. The package depends on `tor`, and a Tor daemon on a Pi 1 for the sake of a data file was not wanted `[reported: part two]`.

**What would change this.** Debian dropping the package, or Tor changing the file's format.

## D7. The source is parsed with `inet_pton`
Date: 2026-10-28. Status: adopted

**Decision.** The capture's source field is parsed with `socket.inet_pton(AF_INET, ...)`.

**Reasoning.** `inet_aton` was the planned parser until a test showed it accepts `1.2.3` and pads it into `1.2.0.3`, so a truncated capture line would have counted in some country `[reported: the lab's notes of 28 October 2026; pinned by tests/test_sfgeo.py]`.

**What would change this.** Nothing that keeps IPv4.

## D8. Ten minutes of silence makes a new arrival
Date: 2026-10-28. Status: adopted

**Decision.** An address counts again only after more than `--idle` seconds, 600 by default, without a packet.

**Reasoning.** A live session sends STUN checks for as long as it runs, about one every ten seconds: 29 from one client in about five minutes `[reported: part two]`. A long session counts once, and a client that drops and returns within ten minutes counts once too. That makes the count a different measure from the proxy's completed connections, which is what lets the two check each other.

**What would change this.** A measured gap between checks in a live session longer than a few minutes.

## D9. `sfgeo.py` stays the deployed file
Date: 2026-11-19. Status: adopted

**Decision.** The repository carries `sfgeo.py` byte for byte as it ran on the Pi when it produced the published numbers, docstring included, and pins it by its hash. Documentation, tests and tools change around it.

**Reasoning.** The repository exists so that a reader can check the published numbers against the code that made them. The module docstring still describes the truncation in the older terms of D4; editing it would break the identity that the hash proves (README).

**What would change this.** A change to the counter itself, which would be a new version: a new `VERSION`, a new deployment, and a README that says which version produced which numbers ([RELEASING.md](RELEASING.md)). D12 says that such changes are wanted; the file at tag `v0.1.2` stays the reference.

## D10. Not a narrower system-call filter
Date: 2026-10-28. Status: rejected for now

**Decision.** The unit has no `SystemCallFilter=`.

**Reasoning.** `systemd-analyze security` scored the unit 3.4, "OK". Restricting system calls to `@system-service` would lower the score, at the risk of a filter that blocks something the capture or the GeoIP load needs `[reported: part two]`.

**What would change this.** A test of the unit with the filter on the Pi: start, a GeoIP load and a day of windows without an error.

## D11. One gate, four-part versions
Date: 2026-11-28. Status: adopted

**Decision.** `make verify` is the repository's only gate and CI runs nothing else. Versions have four parts: the first three are `sfgeo.py`'s `VERSION`, the fourth counts releases that leave `sfgeo.py` as it is.

**Reasoning.** CI that lists checks of its own drifts from the checks a maintainer runs (ENGINEERING.md, section 2). The version scheme keeps the code's version where the published numbers name it, 0.1.2, while documentation and tools are released around it, and matches the four-part scheme most of the owner's repositories use `[measured: their newest versions, 2026-11-28]`.

**What would change this.** A second deliverable in this repository with a version of its own.

## D12. Both: the frozen reference and a tool for other operators
Date: 2026-11-29. Status: adopted, decided by the owner

**Decision.** sfgeo serves both audiences of [MVP.md](MVP.md). Tag `v0.1.2` stays the reference behind the published numbers, and README keeps naming it with its hash. `sfgeo.py` also becomes a tool for other Snowflake proxy operators: it may change, each change a new version released as [RELEASING.md](RELEASING.md) says, beginning with MVP-B.

**Reasoning.** The owner's answer to TODO T2 was a tool for others as well `[reported: the owner, 29 November 2026]`. Keeping the reference costs nothing: the tag and the hash pin it, and the published numbers name 0.1.2 (D9). The changes MVP-B needs, flags for the port range and the filter and a decision on IPv6, are changes to `sfgeo.py` and arrive as new versions, the first of them 0.2.0; T7 and T9 too, if they are taken up.

**What would change this.** No operator other than the owner running sfgeo after MVP-B ships, or a Snowflake proxy release that counts countries for every proxy still in use, which would leave MVP-B without an audience (D2).
