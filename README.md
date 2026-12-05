# Innodata AI Hackathon — Coding Task Factory

**Team:** DinoTitans (leader: Indresh)

A reusable pipeline that generates Harbor-format **new-feature** coding tasks for [`pallets/click`](https://github.com/pallets/click) at stable release **8.5.1** (`base_commit` `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

## Results

Every task scores **0.0** with the do-nothing agent (`nop`) and **1.0** with the reference solution (`oracle`) in real Harbor runs. Lint is clean.

| # | Task folder | Fail-to-pass (new tests) | Pass-to-pass (existing suite) | nop | oracle |
|---|---|---:|---:|---:|---:|
| 1 | `task_1_env_default_interpolation` | 27 | 2435 | 0.0 | 1.0 |
| 2 | `task_2_mutually_exclusive_options` | 19 | 2434 | 0.0 | 1.0 |
| 3 | `task_3_entry_point_commands` | 17 | 2434 | 0.0 | 1.0 |
| 4 | `task_4_echo_aware_spinner` | 22 | 2434 | 0.0 | 1.0 |
| 5 | `task_5_config_file_defaults` | 26 | 2434 | 0.0 | 1.0 |

**Demo video (2:53):** [demo/DinoTitans_click_task_factory_demo.mp4](demo/DinoTitans_click_task_factory_demo.mp4) · [subtitles](demo/DinoTitans_click_task_factory_demo.srt) · [narration script](demo/NARRATION_SCRIPT.md)

## Quickstart

```bash
git clone https://github.com/sainath7448/innodata-click-task-factory.git
cd innodata-click-task-factory
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python run_factory.py
```

Setup, Harbor validation, and the task-format layout are in the sections below.

---

# DinoTitans Coding Task Factory for pallets/click 8.5.1

Team **DinoTitans** (lead: Indresh). Innodata Hackathon 2026.

This repository contains a reusable pipeline that scans a Python repository,
proposes new-feature tasks, validates them empirically, and packages them in
the **Harbor 0.25** task format. It also contains the 5 generated tasks for
`pallets/click` at release **8.5.1**.

| | |
|---|---|
| Repo | https://github.com/pallets/click |
| Tag | `8.5.1` (annotated tag object `57292a92…`; points to commit ↓) |
| `base_commit` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` ("Release version 8.5.1", 2026-11-05) |
| Baseline suite | 2434 passed, 24 skipped, 1 xfailed, 0 failed (31000 stress tests deselected by click's own `-m 'not stress'`) |

## The 5 tasks (`tasks/`)

| # | Folder | Feature | F2P | P2P |
|---|---|---|---|---|
| 1 | `task_1_env_default_interpolation` | `${VAR}` / `${VAR:-fallback}` / `$$` interpolation in option and argument defaults (`interpolate_default=True`) | 27 | 2435 |
| 2 | `task_2_mutually_exclusive_options` | `Option(exclusive_with=...)` with symmetric conflicts and a deterministic `UsageError` | 19 | 2434 |
| 3 | `task_3_entry_point_commands` | `Group(entry_point_group=...)`: lazy plugin subcommands from `importlib.metadata` entry points, with placeholders for broken plugins | 17 | 2434 |
| 4 | `task_4_echo_aware_spinner` | `click.spinner()` / `click.Spinner`: pure-stdlib spinner whose line `click.echo` clears and redraws | 22 | 2434 |
| 5 | `task_5_config_file_defaults` | `click.load_config_file` and `click.config_file_option`: TOML/YAML/JSON defaults with precedence CLI > env > file > default | 26 | 2434 |

Each task folder uses the Harbor layout:

```
task_N_<id>/
├── instruction.md            # only file the evaluated agent sees
├── task.toml                 # schema_version 1.4, [metadata].base_commit, timeouts, separate verifier
├── environment/Dockerfile    # python:3.13-slim (digest-pinned), shallow fetch of click @ base_commit, pip install -e
├── solution/
│   ├── solve.sh              # oracle: git apply solution.diff in /app
│   └── solution.diff         # reference implementation (src/ only)
└── tests/
    ├── test.sh               # verifier entry point, writes /logs/verifier/reward.txt (1 or 0)
    ├── run_tests.py          # in-process pytest runner that checks every F2P/P2P node id
    ├── pytest.ini            # verifier-owned copy of click's pytest config
    ├── test_feature_<id>.py  # hidden feature tests
    ├── fail_to_pass.json     # SWE-bench style node ids (fail before, pass after)
    └── pass_to_pass.json     # node ids that pass before and after (upstream suite and regression guards)
```

## Setup

Prerequisites: **Git**, **Python 3.13**, **Docker** with the Compose v2 plugin
(`docker compose version` must work), and internet access to GitHub and PyPI.

```bash
git clone <this repo> innodata-click-factory && cd innodata-click-factory

# 1. Factory venv (pytest + click 8.5.1 metadata; the code under test is imported from git worktrees)
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# 2. Harbor in its own venv, so it does not share click with the factory
python3.13 -m venv .venv-harbor
.venv-harbor/bin/pip install "harbor==0.25.*"
.venv-harbor/bin/harbor --version       # 0.25.0

# 3. Some click tests (echo_via_pager) need `less` on the host for local validation
sudo apt-get install -y less            # macOS already ships less
```

## Run the factory

```bash
. .venv/bin/activate
python run_factory.py            # clone/pin -> scan -> propose -> validate -> package
# options: --only <spec_id>  -n 5  --out tasks  --llm-cmd "<cmd>"  --python <interp>
```

The factory clones click into `click_repo/` if it is missing, checks that
`8.5.1^{commit} == base_commit`, writes `tasks/task_1..5_*`, and also writes
`tasks/manifest.json` (counts and outcomes) and `tasks/repo_inventory.json`
(the AST scan). The run is deterministic: the same specs give the same
task folders.

## Validate

```bash
# Local (no Docker): nop must give reward 0, oracle must give reward 1
python validate_tasks.py

# Real Harbor runs (Docker): nop must show 0.0, oracle must show 1.0
python validate_tasks.py --skip-local --harbor --harbor-bin .venv-harbor/bin/harbor

# or by hand, for one task:
.venv-harbor/bin/harbor run -p tasks/task_1_env_default_interpolation -a nop    -k 1 -o jobs/nop1    --no-delete -y   # Mean 0.000
.venv-harbor/bin/harbor run -p tasks/task_1_env_default_interpolation -a oracle -k 1 -o jobs/oracle1 --no-delete -y   # Mean 1.000

# Static checks
.venv-harbor/bin/harbor lint tasks/task_*
```

Logs are in `validation_logs/`:

* `baseline_pytest.log`: the upstream test suite at base_commit
* `run_factory.log`: the factory run
* `local/`: local nop/oracle reports
* `harbor/`: Harbor nop/oracle logs, plus each verifier's `report.json` and pytest output
* `summary.json`: the combined results

## Add a new task

1. Create `factory/specs/<id>/` with `spec.toml` (copy an existing one),
   `instruction.md`, `test_feature.py` and `solution.diff`. To make the diff,
   edit a worktree at base_commit and run `git diff -- src`.
2. Run `python run_factory.py --only <id>`. The validator rejects the spec if
   the feature already exists, if a feature test fails with the patch, or if an
   upstream test regresses.
3. Run `python validate_tasks.py --harbor tasks/task_*_<id>`.

See `TECHNICAL_WRITEUP.md` for the design, and `DEMO_SCRIPT.md` for the video script.


## License note

This repository does not add a license file for the factory or task packaging code. [`pallets/click`](https://github.com/pallets/click) is licensed under the **BSD-3-Clause** license. The reference patches in each task's `solution/` and any Click sources included in Harbor job artifacts (under `harbor_jobs/`) derive from Click and remain subject to that license.
