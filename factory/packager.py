"""Write a Harbor task directory from a validated spec."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import __version__
from .catalog import FeatureSpec
from .config import BASE_IMAGE
from .config import FLIT_CORE_VERSION
from .config import PYTEST_VERSION
from .config import RepoTarget
from .config import TASK_ORG
from .config import TEAM
from .config import TEAM_LEAD
from .config import TEMPLATES_DIR
from .validator import ValidationResult


def _render(name: str, **ctx: object) -> str:
    return (TEMPLATES_DIR / name).read_text(encoding="utf-8").format(**ctx)


def _write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(0o755)


def _toml_list(items: list[str]) -> str:
    return ", ".join(json.dumps(i) for i in items)


def package_task(spec: FeatureSpec, result: ValidationResult, index: int,
                 out_dir: Path, target: RepoTarget) -> Path:
    task_dir = out_dir / f"task_{index}_{spec.id}"
    if task_dir.exists():
        shutil.rmtree(task_dir)
    ctx = dict(
        title=spec.title,
        title_escaped=spec.title.replace('"', '\\"'),
        task_id=spec.id,
        task_slug=spec.id.replace("_", "-"),
        package=target.package,
        repo_url=target.url,
        base_commit=target.base_commit,
        tag=target.tag,
        base_image=BASE_IMAGE,
        pytest_version=PYTEST_VERSION,
        flit_version=FLIT_CORE_VERSION,
        test_filename=spec.test_filename,
        org=TASK_ORG,
        team=TEAM,
        team_lead=TEAM_LEAD,
        keywords=_toml_list(spec.tags),
        category=spec.category,
        difficulty=spec.difficulty,
        touched=_toml_list(spec.touched_modules),
        f2p_count=len(result.fail_to_pass),
        p2p_count=len(result.pass_to_pass),
        factory_version=__version__,
    )
    _write(task_dir / "instruction.md", spec.instruction)
    _write(task_dir / "task.toml", _render("task.toml.tmpl", **ctx))
    _write(task_dir / "environment" / "Dockerfile", _render("Dockerfile.tmpl", **ctx))
    _write(task_dir / "solution" / "solution.diff", spec.solution_diff)
    _write(task_dir / "solution" / "solve.sh", _render("solve.sh.tmpl", **ctx), True)
    tests = task_dir / "tests"
    _write(tests / "test.sh", _render("test.sh.tmpl", **ctx), True)
    _write(tests / "run_tests.py", (TEMPLATES_DIR / "run_tests.py").read_text(), True)
    _write(tests / "pytest.ini", (TEMPLATES_DIR / "pytest.ini").read_text())
    _write(tests / spec.test_filename, spec.test_source)
    _write(tests / "fail_to_pass.json", json.dumps(result.fail_to_pass, indent=2) + "\n")
    _write(tests / "pass_to_pass.json", json.dumps(result.pass_to_pass, indent=2) + "\n")
    _write(task_dir / ".gitignore", "__pycache__/\n*.pyc\n.pytest_cache/\n")
    return task_dir
