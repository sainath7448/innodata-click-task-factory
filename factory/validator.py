"""Empirical FAIL_TO_PASS / PASS_TO_PASS derivation in throwaway git worktrees.

For each spec:

1. Create a worktree at the base commit and add the hidden feature test file.
2. Run every test *without* the patch, and record the outcomes.
3. Apply ``solution.diff`` and run every test again.
4. FAIL_TO_PASS = new feature tests that did not pass before and pass after.
   PASS_TO_PASS = all tests (upstream and new) that pass both before and after.
5. Reject the spec if a feature test still fails with the patch, if an
   upstream test regresses, or if FAIL_TO_PASS is empty.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

from .catalog import FeatureSpec
from .config import TEMPLATES_DIR
from .repo import add_worktree
from .repo import git
from .repo import remove_worktree

RUNNER = TEMPLATES_DIR / "run_tests.py"
INI = TEMPLATES_DIR / "pytest.ini"


@dataclass
class ValidationResult:
    spec_id: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    before: dict[str, int]
    after: dict[str, int]
    errors: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _counts(outcomes: dict[str, str]) -> dict[str, int]:
    c: dict[str, int] = {}
    for v in outcomes.values():
        c[v] = c.get(v, 0) + 1
    return c


def run_outcomes(worktree: Path, out: Path, python: str = sys.executable) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(worktree / "src")
    env.pop("PYTEST_ADDOPTS", None)
    proc = subprocess.run(
        [python, str(RUNNER), "--repo", str(worktree), "--ini", str(INI),
         "--outcomes", str(out), "tests"],
        cwd=worktree, env=env, capture_output=True, text=True,
    )
    if not out.exists():
        raise RuntimeError(f"test run failed:\n{proc.stdout}\n{proc.stderr}")
    outcomes = json.loads(out.read_text())
    if not outcomes:  # e.g. a collection error interrupted the whole session
        raise RuntimeError(f"test run collected no outcomes in {worktree}:\n"
                           f"{proc.stdout[-3000:]}\n{proc.stderr[-2000:]}")
    return outcomes


def validate_spec(spec: FeatureSpec, repo: Path, base_commit: str, scratch: Path,
                  python: str = sys.executable) -> ValidationResult:
    wt = scratch / f"wt_{spec.id}"
    add_worktree(repo, wt, base_commit)
    try:
        test_rel = f"tests/{spec.test_filename}"
        (wt / test_rel).write_text(spec.test_source, encoding="utf-8")
        before = run_outcomes(wt, scratch / f"{spec.id}.before.json", python)

        patch = scratch / f"{spec.id}.diff"
        patch.write_text(spec.solution_diff, encoding="utf-8")
        git(wt, "apply", "--check", str(patch))
        git(wt, "apply", str(patch))
        after = run_outcomes(wt, scratch / f"{spec.id}.after.json", python)
    finally:
        remove_worktree(repo, wt)

    new_ids = sorted(k for k in after if k.startswith(test_rel + "::"))
    f2p = [k for k in new_ids if before.get(k) != "passed" and after[k] == "passed"]
    p2p = sorted(k for k, v in after.items()
                 if v == "passed" and before.get(k) == "passed")
    res = ValidationResult(spec.id, f2p, p2p, _counts(before), _counts(after))

    still_failing = [k for k in new_ids if after[k] != "passed"]
    regressions = sorted(k for k, v in before.items()
                         if v == "passed" and after.get(k) != "passed")
    if still_failing:
        res.errors.append(f"feature tests not passing with patch: {still_failing}")
    if regressions:
        res.errors.append(f"upstream regressions: {regressions}")
    if not f2p:
        res.errors.append("no FAIL_TO_PASS tests (feature already present?)")
    new_passing_before = [k for k in new_ids if before.get(k) == "passed"]
    res.log.append(
        f"{spec.id}: before={res.before} after={res.after} "
        f"F2P={len(f2p)} P2P={len(p2p)} "
        f"new-tests-already-passing={len(new_passing_before)}"
    )
    return res
