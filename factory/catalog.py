"""Feature-spec catalog.

Each spec lives in ``factory/specs/<id>/`` and contains:

* ``spec.toml``       metadata (category, touched modules, anchors, novelty probes)
* ``instruction.md``  the only text shown to the evaluated agent
* ``solution.diff``   the reference implementation against the base commit
* ``test_feature.py`` hidden feature tests (copied into ``tests/`` at verify time)
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path


@dataclass
class FeatureSpec:
    id: str
    title: str
    category: str
    difficulty: str
    summary: str
    touched_modules: list[str]
    primary_symbol: str
    anchors: list[str]
    novelty_probes: list[str]
    tags: list[str]
    user_brief: str
    directory: Path
    order: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def instruction(self) -> str:
        return (self.directory / "instruction.md").read_text(encoding="utf-8")

    @property
    def solution_diff(self) -> str:
        return (self.directory / "solution.diff").read_text(encoding="utf-8")

    @property
    def test_source(self) -> str:
        return (self.directory / "test_feature.py").read_text(encoding="utf-8")

    @property
    def test_filename(self) -> str:
        return f"test_feature_{self.id}.py"


REQUIRED = ("spec.toml", "instruction.md", "solution.diff", "test_feature.py")


def load_specs(specs_dir: Path) -> list[FeatureSpec]:
    specs = []
    for d in sorted(p for p in specs_dir.iterdir() if p.is_dir()):
        missing = [f for f in REQUIRED if not (d / f).exists()]
        if missing:
            raise FileNotFoundError(f"spec {d.name} is missing {missing}")
        data = tomllib.loads((d / "spec.toml").read_text(encoding="utf-8"))
        known = FeatureSpec.__dataclass_fields__.keys()
        kwargs = {k: v for k, v in data.items() if k in known}
        extra = {k: v for k, v in data.items() if k not in known}
        specs.append(FeatureSpec(directory=d, extra=extra, **kwargs))
    return sorted(specs, key=lambda s: (s.order, s.id))
