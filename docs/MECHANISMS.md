# Mechanisms

How each part of sfgeo works, enumerated from the code of `sfgeo.py` 0.1.2. [README.md](../README.md) gives the overview and the reasons; this file gives the cases, the edge ones included, so that a claim about what sfgeo does can be checked against a line of code. Labels follow [WRITING.md](WRITING.md): `[measured]` means read from the code, a probe or a command, with what was read after the colon.

## 1. The capture

sfgeo starts [tcpdump](https://www.tcpdump.org/) as `tcpdump -n -l -q -t -p -Q in -i <iface> <filter>` and reads its standard output line by line `[measured: main(), the Popen call]`:

| flag | effect |
|---|---|
| `-n` | no name lookups: an address is never sent to a resolver |
| `-l` | line-buffered output, so each packet reaches sfgeo when it arrives |
| `-q` | the short form of each line, which carries addresses, ports and a length, and no payload |
| `-t` | no timestamp on the line |
| `-p` | the interface stays out of promiscuous mode; with it, `CAP_NET_RAW` alone was enough on the Pi `[reported: part two]` |
| `-Q in` | inbound packets only, so the source address is the client's |
| `-i` | the interface, `--iface`, `eth0` by default |

tcpdump's standard error goes to `/dev/null`. Its messages can name addresses, and nothing reads them `[measured: stderr=subprocess.DEVNULL; tests/test_capture.py feeds a fake tcpdump that writes addresses to its stderr]`.

The filter is `udp dst portrange 61000-61039 and udp[12:4] = 0x2112a442 and not src port 19302`, which libpcap compiles into classic BPF and the kernel runs on every packet, so only the matches reach tcpdump. The UDP header is 8 bytes and the STUN magic cookie starts 4 bytes into the STUN header ([RFC 8489](https://www.rfc-editor.org/rfc/rfc8489), section 5), hence offset 12. Port 19302 is the public STUN server the proxy asks for its own address `[reported: part two of the series]`.

The filter passes IPv4 packets only. The deployed box has IPv6 switched off `[reported: part two]`, and with IPv6 on, the cookie test would still pass nothing over it: [pcap-filter(7)](https://www.tcpdump.org/manpages/pcap-filter.7.html) says arithmetic against transport-layer headers, `udp[12:4]` included, only looks at IPv4 packets `[reported: pcap-filter(7), read 2026-11-28]`.

## 2. A line, from text to a count

`State.packet` handles one line of tcpdump's output `[measured: State.packet]`:

1. A blank line is ignored and counted nowhere.
2. Every other line adds one to `stun_pkts`, before anything is checked. `stun_pkts` therefore includes the lines that go on to count as `parse_err` or `nonpublic_pkts`.
3. A line whose first word is not `IP`, or that has one word only, is a parse error. This covers `IP6` lines and tcpdump's own notices.
4. The second word is the source, `a.b.c.d.port`; the text before its last dot goes to `socket.inet_pton(AF_INET, ...)`, which accepts exactly four decimal octets. A source with no port, three octets, an octet above 255, a decimal or hexadecimal integer, or any other shape is a parse error.
5. A source in one of the nine non-public blocks adds one to `nonpublic_pkts` and goes no further: `0.0.0.0/8`, `10.0.0.0/8`, `100.64.0.0/10`, `127.0.0.0/8`, `169.254.0.0/16`, `172.16.0.0/12`, `192.168.0.0/16`, `224.0.0.0/4` and `240.0.0.0/4` `[measured: NONPUBLIC]`. The documentation blocks (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), `198.18.0.0/15` and `192.0.0.0/24` are not among them: a packet from one of those is counted like any other, under whatever the GeoIP file says for it. The test fixtures rely on that.
6. A public source is hashed and looked up in the table (section 3). If it is new, or has been silent for more than `--idle` seconds (600 by default), its country gets one arrival.

Any exception inside these steps is caught by the main loop and counted as a parse error `[measured: main(), except Exception]`. A defect in the parser would therefore show as `parse_err` above zero, the same canary that a truncated capture line trips.

## 3. The hash, the key and the table

The table maps the first 3 bytes (24 bits) of `HMAC-SHA256(key, address)` to the monotonic time of the address's last packet. The address goes in as its 4 raw bytes `[measured: State.packet]`.

- **The key** is 32 bytes from `os.urandom`, made at start and again at the first window boundary at which the local day of the year has changed. Where the time zone's offset is a whole number of quarter hours, midnight is a boundary, so the key changes when the 23:45 window closes `[inference: State.tick checks tm_yday after each boundary]`. A new key empties the table.
- **Last seen** is updated by every packet, so a client in a live session, which sends a STUN check about every ten seconds `[reported: part two, 29 checks in about five minutes]`, stays one arrival for as long as the session runs.
- **Pruning** happens at each window boundary and removes hashes silent for more than `--idle` seconds. A hash therefore stays between 10 and 25 minutes after its last packet with the defaults: up to one window longer than `--idle` `[inference: 600 s plus a 900 s window]`. `tracked` counts the table before that boundary's pruning.
- **A restart** starts a new key and an empty table, so an address seen on both sides of a restart is counted twice `[inference: State.__init__]`.

The 24 bits make collisions rare and harmless in one direction only: two addresses that share a hash count once. With `T` hashes in the table, a new address is mistaken for a returning one with a probability of about `T / 2^24`, 6 in 100,000 at a thousand hashes `[inference: arithmetic]`. The privacy test sends about 400 addresses, and the chance that any two of them share a hash is `403 × 402 / 2 / 2^24`, about 1 in 207, which is why it allows a shortfall of up to two arrivals `[measured: arithmetic, tests/test_privacy.py]`.

## 4. The GeoIP lookup

`Geo` loads [Tor](https://www.torproject.org/)'s GeoIP file: one range per line, `INTIPLOW,INTIPHIGH,CC`, sorted by the low end `[measured: class Geo]`.

- A line starting with `#` is a comment. A line without exactly three fields is skipped, silently.
- A line whose low end is below the previous one stops the load with `ValueError: geoip not sorted`, and sfgeo exits with status 2.
- An empty country code becomes `??`, as does an address that falls in a gap between ranges.
- The ranges sit in three compact arrays, and a lookup is a binary search. Loading takes 0.2 seconds on a laptop and 24 seconds on a Raspberry Pi 1, and the arrays take about 6 MB `[reported: part two]`. The start line carries the number of ranges loaded and the load time.
- The file is read once, at start. A newer GeoIP file takes effect at the next restart `[inference: Geo is built in main() only]`.

The loader does not check that a range's high end is above its low end, or that ranges do not overlap `[measured: class Geo]`.

## 5. Windows and the timer thread

Windows are aligned to multiples of `--window` seconds since the epoch: with 900 seconds and a time zone offset of a whole number of quarter hours, that is :00, :15, :30 and :45 local time `[inference: State.__init__ and State.tick]`. The label `start` is local time with its UTC offset.

A timer thread wakes every `--sample` seconds (10 by default), samples the sockets and checks whether a boundary has passed `[measured: ticker]`. At a boundary sfgeo writes the window, empties the counters, prunes the table and, on a new day, changes the key.

- **Coverage.** `covered_s` is the part of the window this process saw: from the later of the window's start and the process's start, to the window's end, or to the moment of a stop. A window seen in part carries `"partial": true`.
- **A label can appear twice.** The partial window written at a stop and the partial window of the process started after it carry the same `start`. Their coverage does not overlap, so their counts add up, apart from addresses counted on both sides (section 3) `[inference: main() and State.emit]`.
- **A boundary can be late** by up to `--sample` seconds, the timer's period. Packets that arrive in that interval are counted in the window being closed.
- **A stall longer than a window writes one line.** If the timer does not run for more than one window, because the system was suspended or the thread starved, the next tick writes a single line. It carries the first missed window's label, a `covered_s` of one full window and the counts of the whole stall, and the windows after it get no line `[measured: a probe of State.tick with three boundaries missed, 2026-11-28]`.

**Sockets.** Every sample reads `/proc/net/udp` and `/proc/net/udp6` and counts the sockets whose local port is in the proxy's range `[measured: count_sockets]`. Only the local port is parsed; the remote column, which an unconnected socket shows as zeros anyway, is never read. A file that cannot be read adds nothing, without an error, so on a system without `/proc` the counts are zero. `sock_avg` is `null` for a window with no sample in it.

## 6. Everything sfgeo writes, and how it exits

Every write and every exit in `sfgeo.py` `[measured: the source]`:

| where | what | when |
|---|---|---|
| stdout | the start line, `{"v":1,"event":"start",...}` | once, after the GeoIP file has loaded |
| stdout | one window line | at each boundary, and once more at a stop |
| stderr | `sfgeo: geoip load failed: <type>: <message>` | the GeoIP file failed to load; then exit 2. The message can quote the file's path or a line of it, and no packet has been read yet |
| stderr | `sfgeo: fatal <type>` | an exception in the main program, for example a missing `tcpdump`; then exit 1 |
| stderr | `sfgeo: thread fatal <type>` | an exception in the timer thread; then exit 1 at once |
| stderr | `sfgeo: input ended (tcpdump rc=<n>)` | the capture's output ended; then exit 1 in production, so systemd restarts it, and 0 with `--stdin` |

A stop by SIGTERM writes the window in progress and exits 0 with nothing on stderr. The handler is installed after the capture starts, so a SIGTERM during the GeoIP load ends sfgeo by the signal's default action, before any window exists. In production the capture's pipe decodes text strictly, so a byte that is not UTF-8 would end sfgeo with `sfgeo: fatal UnicodeDecodeError`. With `--stdin`, Python decodes with `surrogateescape` and counts such a line `[reported: the owner's lab notes, 2026-11-19; tests/test_privacy.py accepts either outcome]`. tcpdump's `-q` lines are ASCII `[inference]`.

## 7. The unit

[`systemd/sfgeo.service`](../systemd/sfgeo.service) holds the directives deployed with 0.1.2; README gives the hash that ties them to the deployed unit. What they do, grouped (see [systemd.exec(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) and [systemd.resource-control(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)):

- **Identity and privilege.** `DynamicUser=yes` runs sfgeo as a user allocated at start. `AmbientCapabilities=` and `CapabilityBoundingSet=` both hold `CAP_NET_RAW` and nothing else, and `NoNewPrivileges=yes` stops the process from gaining more.
- **What it can touch.** `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes` and `PrivateDevices=yes` leave the file system read-only and keep the home directories, `/tmp` and devices out of reach. The `Protect*` directives for kernel tunables, modules, logs, control groups, the clock and the host name, with `RestrictNamespaces=`, `RestrictRealtime=`, `LockPersonality=` and `SystemCallArchitectures=native`, close the rest of the kernel surface the job does not need. `RestrictAddressFamilies=` allows packet, IPv4, Unix and netlink sockets.
- **What a crash leaves.** `LimitCORE=0`: no core file, which would be a copy of memory with addresses in it. `UMask=0077` keeps anything the service creates private to its user.
- **Resources.** `MemoryMax=64M` is enforced only where the kernel has the memory controller; README gives the check. `Nice=10` lowers its priority for the CPU.
- **Restart.** `Restart=on-failure` with `RestartSec=30`, so a capture that ends, which exits 1, starts again half a minute later with a new key.
