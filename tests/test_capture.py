"""The production capture path: sfgeo started without --stdin, tcpdump faked.

The privacy test feeds sfgeo through stdin, so it never runs the branch the Pi
runs on: the `subprocess.Popen` that starts tcpdump with its stderr sent to
/dev/null. Measured with coverage on 2026-11-28, those four lines were the only
part of sfgeo.py no test executed. These tests run that branch with a fake
`tcpdump` placed first on PATH. The fake records the arguments it was started
with, writes addresses to its own stderr the way a real capture's messages can,
prints made-up capture lines and exits with a chosen status.

They fail if the arguments differ from the published command, if anything the
fake wrote to its stderr reaches sfgeo's output, if an address appears in that
output at all, if the counts are not the ones the input implies, or if a
missing tcpdump makes sfgeo print more than the error's type.

Standard library only. POSIX only: the fake is a shell script.
"""
import ipaddress
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SFGEO = os.path.join(os.path.dirname(HERE), "sfgeo.py")
GEO = os.path.join(HERE, "fixtures", "geoip")

FAKE = """#!/bin/sh
printf '%s\\n' "$@" > "$SFGEO_FAKE_ARGV"
echo "tcpdump: listening on eth9, link-type EN10MB, 203.0.113.99 198.51.100.200" >&2
echo "tcpdump: 1 packet dropped by kernel for 192.0.2.250" >&2
cat "$SFGEO_FAKE_LINES"
exit 3
"""

# Mapped by the fixture to IR, RU, DE and IR; one repeat; one private; one broken.
LINES = [
    "IP 192.0.2.7.50112 > 192.0.2.115.61004: UDP, length 20\n",
    "IP 198.51.100.23.40001 > 192.0.2.115.61010: UDP, length 20\n",
    "IP 203.0.113.42.33333 > 192.0.2.115.61039: UDP, length 20\n",
    "IP 5.6.7.8.50000 > 192.0.2.115.61000: UDP, length 20\n",
    "IP 192.0.2.7.50112 > 192.0.2.115.61004: UDP, length 20\n",
    "IP 10.1.2.3.50112 > 192.0.2.115.61004: UDP, length 20\n",
    "IP 198.51.10\n",
]
ADDRESSES = ["192.0.2.7", "198.51.100.23", "203.0.113.42", "5.6.7.8", "10.1.2.3",
             "203.0.113.99", "198.51.100.200", "192.0.2.250"]
DOTTED = re.compile(r"(?<![0-9])[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}(?![0-9])")


def published_bpf():
    with open(SFGEO, encoding="utf-8") as fh:
        source = fh.read()
    lo, hi = re.search(r"^PORT_LO, PORT_HI = (\d+), (\d+)$", source, re.M).groups()
    return (f"udp dst portrange {lo}-{hi} "
            "and udp[12:4] = 0x2112a442 and not src port 19302")


class ProductionCapture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sfgeo-capture-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin = os.path.join(self.tmp, "bin")
        os.mkdir(self.bin)
        self.argv_file = os.path.join(self.tmp, "argv")
        self.lines_file = os.path.join(self.tmp, "lines")
        with open(self.lines_file, "w", encoding="ascii") as fh:
            fh.writelines(LINES)

    def run_sfgeo(self, path):
        env = dict(os.environ, PATH=path,
                   SFGEO_FAKE_ARGV=self.argv_file, SFGEO_FAKE_LINES=self.lines_file)
        return subprocess.run(
            [sys.executable, "-I", SFGEO, "--geo", GEO, "--iface", "eth9"],
            env=env, capture_output=True, timeout=60)

    def assert_no_address(self, out):
        text = re.sub(r'"version":"[0-9.]+"', '"version":""', out.decode("utf-8", "replace"))
        self.assertIsNone(DOTTED.search(text), "dotted address-like run in output")
        for dotted in ADDRESSES:
            ip = ipaddress.IPv4Address(dotted)
            for form in (dotted, str(int(ip)), f"{int(ip):08x}"):
                self.assertNotIn(form, text, f"address {dotted} written as {form!r}")
            self.assertNotIn(ip.packed, out)

    def test_capture_path_keeps_tcpdump_quiet(self):
        fake = os.path.join(self.bin, "tcpdump")
        with open(fake, "w", encoding="ascii") as fh:
            fh.write(FAKE)
        os.chmod(fake, stat.S_IRWXU)
        run = self.run_sfgeo(self.bin + os.pathsep + os.environ.get("PATH", os.defpath))

        self.assertEqual(run.returncode, 1, "sfgeo exits 1 when the capture ends")
        self.assertEqual(run.stderr, b"sfgeo: input ended (tcpdump rc=3)\n")
        with open(self.argv_file, encoding="ascii") as fh:
            argv = fh.read().splitlines()
        self.assertEqual(argv, ["-n", "-l", "-q", "-t", "-p", "-Q", "in", "-i", "eth9",
                                published_bpf()])
        records = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual(records[0]["event"], "start")
        window, = records[1:]
        self.assertEqual(window["cc"], {"DE": 1, "IR": 2, "RU": 1})
        self.assertEqual((window["new_clients"], window["stun_pkts"],
                          window["nonpublic_pkts"], window["parse_err"]), (4, 7, 1, 1))
        self.assertIs(window["partial"], True)
        self.assert_no_address(run.stdout + run.stderr)

    def test_missing_tcpdump_prints_the_type_only(self):
        run = self.run_sfgeo(self.bin)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stderr, b"sfgeo: fatal FileNotFoundError\n")
        start, = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual(start["event"], "start")
        self.assert_no_address(run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
