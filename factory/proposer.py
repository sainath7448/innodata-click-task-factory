"""Feature proposal: novelty and anchor checks, plus diversity-aware selection.

The default proposer is deterministic. It works on the curated catalog in
``factory/specs``, so every proposed task already has a reference patch and
hidden tests. An optional *LLM hook* can be plugged in through the
``FACTORY_LLM_CMD`` environment variable (or ``--llm-cmd``). It is any shell
command that reads the repo inventory as JSON on stdin and prints a JSON list
of ``{"title", "category", "summary", "touched_modules"}`` ideas. The ideas are
saved to ``proposals/llm_ideas.json`` as *drafts* for a human to turn into
specs. They are never packaged automatically, because a task without a
validated reference solution and validated tests would not be trustworthy.
No API keys are read or stored by the factory.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .catalog import FeatureSpec
from .scanner import Inventory


@dataclass
class Proposal:
    spec: FeatureSpec
    novel: bool
    anchors_ok: bool
    missing_anchors: list[str]
    present_probes: list[str]
    score: float

    @property
    def accepted(self) -> bool:
        return self.novel and self.anchors_ok


def assess(spec: FeatureSpec, inv: Inventory) -> Proposal:
    missing = [a for a in spec.anchors if not inv.has_symbol(a)]
    present = [p for p in spec.novelty_probes if inv.mentions(p)]
    # Base score: harder tasks that touch more modules score higher.
    score = {"easy": 1.0, "medium": 2.0, "hard": 3.0}.get(spec.difficulty, 1.5)
    score += 0.25 * len(spec.touched_modules)
    return Proposal(spec, not present, not missing, missing, present, score)


def select_diverse(proposals: list[Proposal], n: int) -> list[Proposal]:
    """Greedy selection: never take two specs from the same category or with
    the same primary symbol, and prefer specs whose touched modules overlap
    least with the ones already chosen.
    """
    pool = [p for p in proposals if p.accepted]
    chosen: list[Proposal] = []
    while pool and len(chosen) < n:
        def gain(p: Proposal) -> float:
            used_mods = {m for c in chosen for m in c.spec.touched_modules}
            overlap = len(set(p.spec.touched_modules) & used_mods)
            return p.score - 0.5 * overlap

        pool.sort(key=lambda p: (-gain(p), p.spec.id))
        best = pool.pop(0)
        chosen.append(best)
        pool = [
            p for p in pool
            if p.spec.category != best.spec.category
            and p.spec.primary_symbol != best.spec.primary_symbol
        ]
    return chosen


def run_llm_hook(cmd: str | None, inv: Inventory, out_dir: Path) -> Path | None:
    cmd = cmd or os.environ.get("FACTORY_LLM_CMD")
    if not cmd:
        return None
    payload = json.dumps(inv.to_json())
    res = subprocess.run(shlex.split(cmd), input=payload, capture_output=True,
                         text=True, timeout=600)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "llm_ideas.json"
    try:
        ideas = json.loads(res.stdout)
    except json.JSONDecodeError:
        ideas = {"raw_output": res.stdout, "stderr": res.stderr}
    target.write_text(json.dumps(ideas, indent=2))
    return target
