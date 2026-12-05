#!/usr/bin/env python3
"""Run pytest in-process and record the outcome of every test node ID.

Two modes:

* verify (``--f2p`` and ``--p2p``): run the test files that the lists
  reference. Exit 0 only if every listed test passed. A JSON report is written
  to ``--report``.
* discover (``--outcomes``): run the given paths (default ``tests``) and dump
  ``{nodeid: outcome}`` to the given file. The factory uses this to work out
  FAIL_TO_PASS and PASS_TO_PASS.

Outcomes: passed, failed, skipped, xfailed. A test that is listed but never
reported (for example because of a collection error) counts as "missing" and
fails verification.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


class Recorder:
    def __init__(self) -> None:
        self.outcomes: dict[str, str] = {}

    def pytest_runtest_logreport(self, report):  # noqa: ANN001
        nodeid = report.nodeid
        prev = self.outcomes.get(nodeid)
        if report.failed:
            outcome = "failed"
        elif report.skipped:
            outcome = "xfailed" if hasattr(report, "wasxfail") else "skipped"
        elif report.when == "call":
            outcome = "passed"
        else:
            outcome = prev or "passed"
        if prev == "failed":
            outcome = "failed"
        self.outcomes[nodeid] = outcome


def run(repo: Path, ini: Path, paths: list[str]) -> dict[str, str]:
    import pytest

    os.chdir(repo)
    rec = Recorder()
    args = ["-c", str(ini), "--rootdir", str(repo), "-q", "-rfE",
            "--no-header", "-o", "console_output_style=classic", *paths]
    pytest.main(args, plugins=[rec])
    return rec.outcomes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="/app", type=Path)
    ap.add_argument("--ini", default=Path(__file__).with_name("pytest.ini"), type=Path)
    ap.add_argument("--f2p", type=Path)
    ap.add_argument("--p2p", type=Path)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--outcomes", type=Path)
    ap.add_argument("paths", nargs="*")
    ns = ap.parse_args()
    repo = ns.repo.resolve()
    ini = ns.ini.resolve()

    if ns.outcomes:
        outcomes = run(repo, ini, ns.paths or ["tests"])
        ns.outcomes.write_text(json.dumps(outcomes, indent=1, sort_keys=True))
        return 0

    f2p = json.loads(ns.f2p.read_text())
    p2p = json.loads(ns.p2p.read_text())
    files = sorted({n.split("::", 1)[0] for n in f2p + p2p})
    outcomes = run(repo, ini, files)

    def bad(ids: list[str]) -> list[str]:
        return [i for i in ids if outcomes.get(i) != "passed"]

    f2p_bad, p2p_bad = bad(f2p), bad(p2p)
    report = {
        "fail_to_pass": {"total": len(f2p), "passed": len(f2p) - len(f2p_bad),
                         "not_passed": {i: outcomes.get(i, "missing") for i in f2p_bad}},
        "pass_to_pass": {"total": len(p2p), "passed": len(p2p) - len(p2p_bad),
                         "not_passed": {i: outcomes.get(i, "missing") for i in p2p_bad}},
        "resolved": not f2p_bad and not p2p_bad,
    }
    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(json.dumps(report, indent=2))
    print(
        f"FAIL_TO_PASS {report['fail_to_pass']['passed']}/{len(f2p)} passed; "
        f"PASS_TO_PASS {report['pass_to_pass']['passed']}/{len(p2p)} passed; "
        f"resolved={report['resolved']}"
    )
    return 0 if report["resolved"] else 1


if __name__ == "__main__":
    sys.exit(main())
