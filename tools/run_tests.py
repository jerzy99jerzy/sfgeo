#!/usr/bin/env python3
"""Run the test suite, and refuse a run in which no test ran.

`python3 -m unittest discover -s tests -v` is what README tells a reader to
run, and it stays the way to check sfgeo with nothing but Python. The gate
runs this file instead, for one reason: on Python 3.11, the oldest version
sfgeo supports, `unittest discover` exits 0 when it finds no tests at all,
where 3.12 and later exit 5 [measured: an empty directory under 3.11, 3.12 and
3.13, 2026-11-28]. A suite renamed or emptied by mistake would pass the 3.11
leg of the matrix.

Exit code 1 on any failure or error, or when no test ran. Skipped tests are
listed with their reasons, because a skipped test is a check that did not run.
"""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent.parent / "tests"


def main() -> int:
    started = time.monotonic()
    suite = unittest.defaultTestLoader.discover(str(TESTS), top_level_dir=str(TESTS))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    for test, reason in result.skipped:
        print(f"run-tests: skipped {test.id()}: {reason}")
    if result.testsRun == 0:
        print("run-tests: FAIL  no test ran; an empty suite is not a pass")
        return 1
    print(f"run-tests: {result.testsRun} tests, {len(result.skipped)} skipped, "
          f"{time.monotonic() - started:.1f} s")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
