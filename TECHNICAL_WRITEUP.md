# Technical Write-up: DinoTitans Coding Task Factory

Team DinoTitans (lead: Indresh). Target: `pallets/click` at tag `8.5.1`,
`base_commit = cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

## 1. Models and tools used

| Kind | Name | Used for |
|---|---|---|
| AI assistant | **Grok Bot** (the team's AI coding assistant) | Read the click source, drafted the feature specs, wrote the reference implementations, hidden tests, pipeline code and docs. A human reviewed the results. No model is called at factory run time. |
| LLM hook (optional, off by default) | Any command set in `FACTORY_LLM_CMD` / `--llm-cmd` | Produces idea drafts only (`proposals/llm_ideas.json`). Not used to build the 5 submitted tasks. |
| Language | Python 3.13 (3.13.5 on the build host, 3.13.18 in the task image) | Factory, tests, task images |
| Test runner | pytest 9.2.0 | Baseline, F2P/P2P derivation, verifier |
| Benchmark harness | Harbor 0.25.0 (`harbor run`, `harbor lint`) | Packaging format, nop/oracle validation |
| Containers | Docker 26.1 + Compose 2.26, image `python:3.13-slim-bookworm@sha256:f0fa218d…` | Task environment |
| VCS | git 2.x (worktrees, `git apply`, shallow fetch by SHA) | Pinning, patch application, isolation |
| Stdlib | `ast`, `tomllib`, `importlib.metadata`, `json`, `subprocess` | Repo scan, spec loading, validation |

No API keys, tokens or secrets are used, stored or needed anywhere.

## 2. Pipeline architecture

```
run_factory.py
  └─ factory/repo.py       clone, pin base_commit, check  tag^{commit} == base_commit
  └─ factory/scanner.py    AST inventory: modules, classes, methods, kwargs, public API, imports
  └─ factory/catalog.py    load specs/<id>/{spec.toml, instruction.md, solution.diff, test_feature.py}
  └─ factory/proposer.py   novelty and anchor checks, plus diversity-aware greedy selection (+ optional LLM hook)
  └─ factory/validator.py  git worktree per spec: run all tests before and after the patch, derive F2P/P2P
  └─ factory/packager.py   render templates/ into a Harbor task dir
validate_tasks.py          local nop/oracle equivalent, plus real `harbor run -a nop|oracle`
```

* **Scan → propose.** Each spec declares *anchors*: symbols it extends, such
  as `Group.get_command`. These must exist in the AST inventory at the base
  commit. Each spec also declares *novelty probes*: the public names it adds,
  such as `entry_point_group`. These must not appear anywhere in the package
  as an identifier, keyword, import or export. This is how the factory checks
  that each feature does not already exist upstream at the base commit. On
  top of that, the validator requires at least one hidden test to fail without
  the patch.
* **Empirical labelling.** FAIL_TO_PASS and PASS_TO_PASS are never written by
  hand. The validator runs the whole suite plus the hidden file in a clean
  worktree twice, without and with `solution.diff`, using the same
  `run_tests.py` and `pytest.ini` that the verifier uses:
  * F2P is the set of new tests that do not pass before and pass after.
  * P2P is every test that passes in both runs. That is the whole upstream suite
    (2434) plus any new test that already passed at base, as a
    regression guard (task 1 has one).
  * The spec is rejected if a feature test fails with the patch, if any
    upstream test regresses, or if F2P is empty.
* **Packaging.** Templates are rendered with pinned constants: commit, image
  digest, and pytest and flit_core versions.

## 3. Harbor format decisions

* `task.toml`: `schema_version = "1.4"`, a `[task]` package section
  (`dinotitans/click-<id>`), and `[metadata]` with `base_commit`, repo, tag,
  category, difficulty, F2P/P2P counts and touched modules. It also sets
  timeouts (agent 3600 s, verifier 900 s, build 1200 s) and resources (2 CPUs,
  4 GB). `base_commit` is under `[metadata]` because Harbor's
  `unknown-config-field` lint rule rejects unknown top-level keys.
  `harbor lint` reports no findings with its default rules.
* **Separate verifier.** `verifier.environment_mode = "separate"` and
  `artifacts = [{source="/app/src"}]`. After the agent finishes, only
  `/app/src` is copied into a *fresh* copy of the task image, and the tests run
  there. Edits to tests, `pyproject.toml`, `conftest.py` or site-packages
  therefore cannot affect grading.
* **Tamper-resistant test run.** `test.sh` runs
  `git checkout <base_commit> -- tests`, copies in the hidden file, and runs
  pytest with a verifier-owned `pytest.ini` (`-c`). It checks *each* listed
  node id. A missing id, for example after a collection error, counts as a
  failure. It writes `1` or `0` to `/logs/verifier/reward.txt`, plus
  `report.json` and the pytest output.
* **Environment.** Digest-pinned `python:3.13-slim-bookworm`, then
  `git fetch --depth 1 origin <sha>`, so no later upstream history (and no
  future implementations of these features) is visible. Then
  `pip install -e /app` plus pinned pytest. `less` is installed because the
  upstream `echo_via_pager` tests need it.
* **Oracle.** `solution/solve.sh` runs `git apply solution.diff` in `/app`.

## 4. How the tasks are kept different

Each spec has a `category`, a `primary_symbol` and a list of `touched_modules`.
The proposer's greedy selector never picks two specs with the same category or
primary symbol, and it penalizes overlap in touched modules. The resulting 5
tasks cover different subsystems and skills:

| Task | Subsystem | Skill exercised |
|---|---|---|
| 1 env interpolation | `Parameter.get_default` / value resolution | parsing a small template grammar, source-aware behaviour (CLI/env/default_map are not expanded), help vs runtime |
| 2 mutual exclusion | `Command.parse_args` / `ParameterSource` | cross-parameter validation, deterministic error ordering, resilient parsing |
| 3 entry-point plugins | `Group.get_command` / `list_commands` | `importlib.metadata`, lazy imports, caching, failure isolation (placeholder commands) |
| 4 spinner | `termui` + `utils.echo` | exact terminal output protocol, a background thread, a global hook in `echo` |
| 5 config files | `decorators` + `Context.default_map` | file formats (TOML/YAML/JSON), eager options, deep merge, precedence, error mapping |

Difficulty ranges from medium to hard. The patches are 75–245 added lines in 1–3 files.
Every instruction states the exact public API, error messages and edge cases
that the hidden tests check, without describing how to implement them.

## 5. Assumptions and limitations

* The tag `8.5.1` was verified to peel to `cf19179e…`. The baseline suite at
  that commit has 0 failures on the host once `less` is installed (24
  echo_via_pager tests fail without it, so the image installs it).
* The 31000 `stress`-marked tests are deselected, as in click's own
  configuration. They are not part of P2P.
* `import click` must stay light: `tests/test_imports.py` is in P2P. The
  instructions say so, so solutions must import `tomllib`, `importlib.metadata`
  and `yaml` lazily.
* The YAML tests inject a fake `yaml` module (`safe_load`), so they do not
  depend on PyYAML being installed. PyYAML is deliberately not installed in the image.
* The spinner tests use a `StringIO` subclass with `isatty()` returning `True`
  and `interval=None` for deterministic bytes. One test checks the real
  background thread with a 2 s timeout.
* The catalog is curated, and the optional LLM hook only produces drafts. A
  task without a validated reference solution is never packaged automatically.
* The agent and verifier run as root inside the container (Harbor's default).
  The `root-agent` lint rule is not in Harbor's default set.
