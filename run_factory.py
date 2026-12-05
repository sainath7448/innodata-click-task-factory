#!/usr/bin/env python3
"""DinoTitans Coding Task Factory: generate Harbor tasks for pallets/click 8.5.1.

    python run_factory.py                  # full run: clone, scan, propose, validate, package
    python run_factory.py --only config_file_defaults
    python run_factory.py --llm-cmd "my-llm-cli --json"   # optional idea drafts

The output goes to ./tasks (task_1_* ... task_5_*), plus tasks/manifest.json and
tasks/repo_inventory.json.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

from factory.catalog import load_specs
from factory.config import ROOT
from factory.config import RepoTarget
from factory.config import SPECS_DIR
from factory.packager import package_task
from factory.proposer import assess
from factory.proposer import run_llm_hook
from factory.proposer import select_diverse
from factory.repo import ensure_clone
from factory.repo import verify_commit
from factory.scanner import scan_package
from factory.validator import validate_spec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-dir", type=Path, default=ROOT / "click_repo")
    ap.add_argument("--out", type=Path, default=ROOT / "tasks")
    ap.add_argument("--specs", type=Path, default=SPECS_DIR)
    ap.add_argument("--scratch", type=Path, default=ROOT / "work" / "factory_scratch")
    ap.add_argument("-n", "--num-tasks", type=int, default=5)
    ap.add_argument("--only", action="append", help="restrict to spec id(s)")
    ap.add_argument("--llm-cmd", default=None, help="optional idea-generation hook")
    ap.add_argument("--python", default=sys.executable,
                    help="interpreter with pytest installed, used for validation")
    ns = ap.parse_args()
    target = RepoTarget()

    print(f"[1/6] clone + pin {target.url} @ {target.base_commit}")
    repo = ensure_clone(target, ns.repo_dir)
    check = verify_commit(target, repo)
    print(f"      tag {check.tag} -> {check.tag_commit} | describe={check.describe!r} "
          f"| matches={check.matches} | {check.subject} ({check.commit_date})")
    if not check.matches:
        print("      WARNING: base_commit does not match the tag", file=sys.stderr)

    print("[2/6] scan repository (AST inventory)")
    inv = scan_package(repo / target.src_subdir, repo / target.tests_subdir)
    print(f"      {len(inv.modules)} modules, {len(inv.public_api)} public names, "
          f"{len(inv.test_files)} test files, ~{inv.test_count_estimate} test functions")

    print("[3/6] load spec catalog + optional LLM hook")
    specs = load_specs(ns.specs)
    if ns.only:
        specs = [s for s in specs if s.id in ns.only]
    ideas = run_llm_hook(ns.llm_cmd, inv, ROOT / "proposals")
    if ideas:
        print(f"      LLM idea drafts written to {ideas}")

    print("[4/6] propose (novelty + anchors + diversity)")
    proposals = [assess(s, inv) for s in specs]
    for p in proposals:
        print(f"      {p.spec.id:28s} novel={p.novel} anchors_ok={p.anchors_ok} "
              f"score={p.score:.2f} {p.missing_anchors or ''}{p.present_probes or ''}")
    chosen = select_diverse(proposals, ns.num_tasks)
    order = {s.id: i for i, s in enumerate(specs)}
    chosen.sort(key=lambda p: order[p.spec.id])  # stable, catalog order
    print(f"      selected: {[p.spec.id for p in chosen]}")

    print("[5/6] validate in git worktrees (derive FAIL_TO_PASS / PASS_TO_PASS)")
    ns.scratch.mkdir(parents=True, exist_ok=True)
    results = []
    for p in chosen:
        r = validate_spec(p.spec, repo, target.base_commit, ns.scratch, ns.python)
        print("      " + r.log[-1])
        for e in r.errors:
            print(f"      ERROR {e}", file=sys.stderr)
        results.append((p, r))
    if any(not r.ok for _, r in results):
        print("validation failed; not packaging", file=sys.stderr)
        return 1

    print(f"[6/6] package Harbor tasks into {ns.out}")
    ns.out.mkdir(parents=True, exist_ok=True)
    for p, _ in results:  # drop stale folders of the specs being regenerated
        for old in ns.out.glob(f"task_*_{p.spec.id}"):
            shutil.rmtree(old)
    manifest_path = ns.out / "manifest.json"
    previous = (json.loads(manifest_path.read_text())["tasks"]
                if ns.only and manifest_path.exists() else [])
    manifest = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "repo": target.url, "tag": target.tag, "base_commit": target.base_commit,
        "commit_check": check.__dict__, "tasks": [],
    }
    regenerated = {p.spec.id for p, _ in results}
    manifest["tasks"] = [t for t in previous if t["id"] not in regenerated]
    for i, (p, r) in enumerate(results, 1):
        d = package_task(p.spec, r, p.spec.order or i, ns.out, target)
        manifest["tasks"].append({
            "dir": d.name, "id": p.spec.id, "title": p.spec.title,
            "category": p.spec.category, "difficulty": p.spec.difficulty,
            "touched_modules": p.spec.touched_modules,
            "fail_to_pass": len(r.fail_to_pass), "pass_to_pass": len(r.pass_to_pass),
            "outcomes_before": r.before, "outcomes_after": r.after,
        })
        print(f"      wrote {d}  F2P={len(r.fail_to_pass)} "
              f"P2P={len(r.pass_to_pass)}")
    manifest["tasks"].sort(key=lambda t: t["dir"])
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (ns.out / "repo_inventory.json").write_text(json.dumps(inv.to_json(), indent=1))
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
