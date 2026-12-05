# Demo video script (about 2.5 minutes)

**0:00–0:15 Intro** (camera or title slide)
"Hi, we're team DinoTitans, led by Indresh. We built a Coding Task Factory: a
pipeline that turns a real repository into Harbor-format coding tasks for
new features. Our target is pallets/click at release 8.5.1."

**0:15–0:35 Pinning** (terminal)
```bash
git -C click_repo rev-parse '8.5.1^{commit}'     # cf19179e…
tail -1 validation_logs/baseline_pytest.log      # 2434 passed, 0 failed
```
"The base commit is exactly the 8.5.1 tag, and the whole upstream suite passes there."

**0:35–1:05 Run the factory** (terminal)
```bash
python run_factory.py
```
Point at the six stages: clone/pin, AST scan, spec catalog, propose (novelty
and diversity), validate in git worktrees, package. "FAIL_TO_PASS and
PASS_TO_PASS aren't written by hand. We run every test with and without the
reference patch and derive them."

**1:05–1:35 One task up close** (editor)
Open `tasks/task_3_entry_point_commands/`: `instruction.md` (API, acceptance
criteria, broken-plugin edge cases), `task.toml` (base_commit, timeouts,
separate verifier), `environment/Dockerfile` (digest-pinned, shallow fetch of
the exact SHA), `tests/fail_to_pass.json`.
"The verifier only takes /app/src from the agent and grades it in a fresh
container, so editing the tests can't help."

**1:35–2:10 Harbor validation** (terminal)
```bash
harbor run -p tasks/task_3_entry_point_commands -a nop    -k 1 -o jobs/n --no-delete -y   # Mean 0.000
harbor run -p tasks/task_3_entry_point_commands -a oracle -k 1 -o jobs/o --no-delete -y   # Mean 1.000
cat validation_logs/summary.json
```
"All five tasks: nop gives 0.0 and oracle gives 1.0, and harbor lint is clean."

**2:10–2:30 Variety and wrap-up** (README table)
"The five tasks hit five different subsystems: default resolution, cross-option
validation, plugin discovery, terminal UI, and config files. The factory is
reusable: add a spec folder and rerun. Thanks!"
