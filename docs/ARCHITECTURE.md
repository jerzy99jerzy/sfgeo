# Architecture

sfgeo is one Python file and one systemd unit. This is what talks to what, with an index from each block of the diagram to the code that implements it and to the section that explains it. The index is a table so that a rename leaves a visibly stale row, and `tests/lint_claims.py` fails when a name in its code column no longer exists in `sfgeo.py`.

```mermaid
flowchart LR
    nic["network interface"] --> bpf["kernel filter: inbound UDP to the proxy's ports with the STUN cookie"]
    bpf --> td["tcpdump, one text line per packet"]
    td -- "pipe" --> loop["main loop"]
    loop --> parse{"a public IPv4 source?"}
    parse -- "no" --> canary["parse_err or nonpublic_pkts"]
    parse -- "yes" --> hmac["24 bits of an HMAC with the day's key"]
    hmac --> table{"in the table, seen in the last 10 minutes?"}
    table -- "no" --> geo["GeoIP lookup in a local file"]
    geo --> cc["one arrival for the country"]
    table -- "yes" --> same["no new arrival"]
    timer["timer thread, every 10 s"] --> sockets["socket count from /proc"]
    timer --> boundary["window boundary"]
    boundary --> line["one JSON line on stdout"]
    line --> journal["journald"]
```

The same graph in D2 is [`architecture.d2`](architecture.d2). Its first line is the command that renders it to SVG with D2's ELK layout. GitHub renders only the Mermaid version, and `tests/lint_mermaid.py` fails when the two copies stop drawing the same nodes, labels, shapes and edges. The SVG is not in the repository yet ([TODO](../TODO.md) T13).

| block | code in `sfgeo.py` | explained in |
|---|---|---|
| kernel filter | `BPF`, `PORT_LO`, `PORT_HI` | [README, How it counts](../README.md#how-it-counts); [MECHANISMS 1](MECHANISMS.md#1-the-capture) |
| tcpdump | `main` | [MECHANISMS 1](MECHANISMS.md#1-the-capture) |
| main loop | `main`, `State.packet` | [MECHANISMS 2](MECHANISMS.md#2-a-line-from-text-to-a-count) |
| a public IPv4 source | `NONPUBLIC`, `cidr_ranges`, `State._is_nonpublic` | [MECHANISMS 2](MECHANISMS.md#2-a-line-from-text-to-a-count) |
| HMAC and the day's key | `State.packet`, `State._rotate_key` | [MECHANISMS 3](MECHANISMS.md#3-the-hash-the-key-and-the-table) |
| the table | `State.seen`, `State.tick` | [MECHANISMS 3](MECHANISMS.md#3-the-hash-the-key-and-the-table) |
| GeoIP lookup | `Geo`, `Geo.lookup` | [MECHANISMS 4](MECHANISMS.md#4-the-geoip-lookup) |
| timer thread | `ticker`, `State.sample`, `count_sockets` | [MECHANISMS 5](MECHANISMS.md#5-windows-and-the-timer-thread) |
| window boundary | `State.tick`, `State.emit`, `State._reset` | [MECHANISMS 5](MECHANISMS.md#5-windows-and-the-timer-thread) |
| JSON line | `State.emit` | [README, the field table](../README.md#how-it-counts); [MECHANISMS 6](MECHANISMS.md#6-everything-sfgeo-writes-and-how-it-exits) |
| errors and exits | `_quiet_hook`, `_quiet_thread_hook`, `_term` | [MECHANISMS 6](MECHANISMS.md#6-everything-sfgeo-writes-and-how-it-exits) |

## Boundaries

- **The kernel and tcpdump** see every matching packet, address included; sfgeo sees tcpdump's text. Nothing upstream of the pipe is sfgeo's code, and the unit confines both processes ([MECHANISMS 7](MECHANISMS.md#7-the-unit)).
- **The process's memory** holds the day's key, the table of hashes and, until Python reuses the memory, recently freed addresses. Nothing in it is written anywhere ([THREAT-MODEL](THREAT-MODEL.md)).
- **The journal** receives counts only. Where the lines go after the journal is the deployment's business; the owner's ships them to a log collector ([THREAT-MODEL, T2](THREAT-MODEL.md#t2-someone-who-reads-the-counts)).
- **The trend script** in [`trend/`](../trend/) never touches sfgeo or its input. It reads a daily export of the counts and is independent of the counter's code.
