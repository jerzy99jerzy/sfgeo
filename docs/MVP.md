# Release criteria

[TODO.md](../TODO.md) says what is not done; this file says what finished means, for each audience sfgeo could serve (ENGINEERING.md, section 5). The two audiences are two products. The owner decided on 29 November 2026 that sfgeo serves both ([DECISIONS.md](DECISIONS.md), D12): MVP-A stays the reference, and MVP-B is the next product. Labels follow [WRITING.md](WRITING.md).

## MVP-A: the reference behind the published numbers

**Audience.** A reader of *Snowflake on a Raspberry Pi* who wants to check the country figures against the code that produced them, and a reviewer judging the method.

**What it has to prove.** That the code here is the code that ran, that it kept no address, and that the trend result follows from the data.

**Definition of done.**

- [x] `sfgeo.py` byte for byte the deployed file, pinned by its hash and checked on every run (tag `v0.1.2`).
- [x] The unit's directives the deployed ones, pinned by their hash (published at `v0.1.2`, checked from 0.1.2.1).
- [x] The privacy rule as a test anyone can run with nothing but Python (`v0.1.2`).
- [x] The production capture path tested, with tcpdump's own messages shown not to reach the output (0.1.2.1).
- [x] Every guarantee of the privacy rule observed failing when broken on purpose (0.1.2.1, `tools/mutation.py`).
- [x] The trend result pinned to the committed daily data (`v0.1.2`).
- [ ] The GeoIP file behind the numbers identified by its package version and hash (T3).
- [ ] The fifteen-minute lines in the owner's log collector coarsened to hourly, as part two of the series said would come next (T1). The item belongs to the deployment, and it is the one open point of the privacy rule that part two names.
- [ ] Part three's full month, when its update is published: the 21-day export beside the 18-day one (T5).

**Distance.** One reading on the Pi (T3), one change to the log collector (T1) and one export (T5). None of them is code `[inference]`.

**Out of scope.** New capabilities. A change to `sfgeo.py` is a new version, and belongs to MVP-B.

## MVP-B: a counter another proxy operator can run

**Audience.** An operator of a Snowflake proxy who wants per-country counts without keeping addresses, on a packaged proxy too old to count countries itself. Part two names that use: the counter "still has a use for packaged proxies and gives a concurrency figure the built-in one does not" `[reported: part two]`.

**What it has to prove.** That it installs from the README on a box nobody here has seen, works with that box's port range and interface without editing code, and says what it cannot count there.

**Definition of done.**

- [ ] The README followed from zero on a fresh Debian or Raspberry Pi OS box, with every place it stopped fixed (T8).
- [ ] The port range and the filter set by command-line flags. Today they are constants at the top of `sfgeo.py`, so this is a new version (D12).
- [ ] IPv6 decided: counted, or refused at start with a message that says so; a decision for the first code release.
- [ ] Sockets per session measured, so that the socket count reads as sessions (T4).
- [ ] Forged arrivals bounded on a proxy whose ports are reachable from anywhere (T7).

**Distance.** One code release, 0.2.0, and a probe on a fresh box `[estimate: a few sessions]`. The decision it waited on is D12.

**Out of scope.** Proxies at 2.11.0 or later, which count countries themselves: part two's advice is to try their counter first (D2).
