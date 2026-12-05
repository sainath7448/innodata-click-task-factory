#!/usr/bin/env python3
"""Validate packaged Harbor tasks.

    python validate_tasks.py                    # local checks for every tasks/task_*
    python validate_tasks.py --harbor           # also run Harbor nop (expect 0.0) and oracle (expect 1.0)
    python validate_tasks.py --harbor --harbor-bin .venv-harbor/bin/harbor tasks/task_2_*

Local check (no Docker needed): in a throwaway git worktree at base_commit,
copy the hidden test file in and run tests/run_tests.py against the task's
FAIL_TO_PASS / PASS_TO_PASS lists, the same way tests/test.sh does inside the
container:
  * "nop"    : nothing applied  -> must NOT resolve (reward 0)
  * "oracle" : solution.diff    -> must resolve     (reward 1)
Harbor check: runs the real `harbor run ... -a nop|oracle -k 1 --no-delete -y`
and reads the mean reward from the job's result.json.

All logs go to validation_logs/; a summary goes to validation_logs/summary.json.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from factory.config import ROOT
from factory.repo import add_worktree
from factory.repo import git
from factory.repo import remove_worktree

LOGS = ROOT / "validation_logs"


def local_check(task: Path, repo: Path, python: str) -> dict:
    cfg = tomllib.loads((task / "task.toml").read_text())
    base = cfg["metadata"]["base_commit"]
    tests = task / "tests"
    test_file = Path(cfg["metadata"]["test_file"]).name
    out: dict = {}
    for mode in ("nop", "oracle"):
        wt = ROOT / "work" / f"validate_{task.name}_{mode}"
        add_worktree(repo, wt, base)
        try:
            if mode == "oracle":
                git(wt, "apply", str(task / "solution" / "solution.diff"))
            shutil.copy(tests / test_file, wt / "tests" / test_file)
            env = dict(os.environ, PYTHONPATH=str(wt / "src"))
            report = LOGS / "local" / f"{task.name}.{mode}.report.json"
            report.parent.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [python, str(tests / "run_tests.py"), "--repo", str(wt),
                 "--ini", str(tests / "pytest.ini"),
                 "--f2p", str(tests / "fail_to_pass.json"),
                 "--p2p", str(tests / "pass_to_pass.json"),
                 "--report", str(report)],
                cwd=wt, env=env, capture_output=True, text=True,
            )
            (LOGS / "local" / f"{task.name}.{mode}.log").write_text(
                proc.stdout + proc.stderr)
            reward = 1.0 if proc.returncode == 0 else 0.0
            summary = proc.stdout.strip().splitlines()[-1] if proc.stdout else ""
            out[mode] = {"reward": reward, "summary": summary}
        finally:
            remove_worktree(repo, wt)
    out["ok"] = out["nop"]["reward"] == 0.0 and out["oracle"]["reward"] == 1.0
    return out


def harbor_check(task: Path, harbor: str) -> dict:
    out: dict = {}
    for agent, expected in (("nop", 0.0), ("oracle", 1.0)):
        job_dir = ROOT / "harbor_jobs" / f"{task.name}__{agent}"
        if job_dir.exists():
            shutil.rmtree(job_dir)
        cmd = [harbor, "run", "-p", str(task), "-a", agent, "-k", "1",
               "-o", str(job_dir), "--no-delete", "-y"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        log = LOGS / "harbor" / f"{task.name}.{agent}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("$ " + " ".join(cmd) + "\n\n" + proc.stdout + proc.stderr)
        mean = None
        for res in job_dir.glob("*/result.json"):
            data = json.loads(res.read_text())
            for ev in data["stats"]["evals"].values():
                mean = ev["metrics"][0]["mean"]
        # keep the verifier's own report next to the log
        for rep in job_dir.glob("*/*/verifier/report.json"):
            shutil.copy(rep, LOGS / "harbor" / f"{task.name}.{agent}.verifier_report.json")
        for po in job_dir.glob("*/*/verifier/pytest_output.txt"):
            shutil.copy(po, LOGS / "harbor" / f"{task.name}.{agent}.verifier_output.txt")
        out[agent] = {"mean_reward": mean, "expected": expected,
                      "ok": mean == expected, "exit_code": proc.returncode}
    out["ok"] = all(out[a]["ok"] for a in ("nop", "oracle"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="*", type=Path)
    ap.add_argument("--repo-dir", type=Path, default=ROOT / "click_repo")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--harbor", action="store_true")
    ap.add_argument("--harbor-bin", default=shutil.which("harbor") or "harbor")
    ap.add_argument("--skip-local", action="store_true")
    ns = ap.parse_args()
    tasks = ns.tasks or sorted(p for p in (ROOT / "tasks").glob("task_*") if p.is_dir())
    LOGS.mkdir(exist_ok=True)
    summary_path = LOGS / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    all_ok = True
    for task in tasks:
        task = task.resolve()
        entry = summary.setdefault(task.name, {})
        entry["fail_to_pass"] = len(json.loads((task / "tests/fail_to_pass.json").read_text()))
        entry["pass_to_pass"] = len(json.loads((task / "tests/pass_to_pass.json").read_text()))
        if not ns.skip_local:
            entry["local"] = local_check(task, ns.repo_dir, ns.python)
            print(f"{task.name}: local nop={entry['local']['nop']['reward']} "
                  f"oracle={entry['local']['oracle']['reward']} ok={entry['local']['ok']}")
            all_ok &= entry["local"]["ok"]
        if ns.harbor:
            entry["harbor"] = harbor_check(task, ns.harbor_bin)
            print(f"{task.name}: harbor nop={entry['harbor']['nop']['mean_reward']} "
                  f"oracle={entry['harbor']['oracle']['mean_reward']} "
                  f"ok={entry['harbor']['ok']}")
            all_ok &= entry["harbor"]["ok"]
        summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    print("ALL OK" if all_ok else "SOME CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
