# DinoTitans demo video: narration script

Video: `DinoTitans_click_task_factory_demo.mp4` (1920x1080, H.264 + AAC, 2:54). Voice: Microsoft Edge neural TTS `en-US-AndrewNeural` (via edge-tts), rate +4%. Subtitles are burned in and also embedded as a soft track; the same cues are in `DinoTitans_click_task_factory_demo.srt`.

All terminal footage is real pty recordings made on 5 Dec 2026 in a fresh unzip of `innodata-click-factory.zip` under `/tmp/dinotitans_demo`. Long waits (pip installs, test runs, Docker builds) are sped up and labelled on screen with a yellow `SPED UP xN · real time m:ss` badge. Typed commands are played at up to 1.8x.

## 0:00.0 – 0:19.5  Title card

Hi, we're team DinoTitans, led by Indresh, for the Innodata Hackathon. Our Coding Task Factory turns a real repository into Harbor-format coding tasks for new features. The target is pallets click, release 8.5.1, commit c-f-1-9-1-7-9-e.

## 0:19.5 – 0:38.3  Folder tree (fresh unzip of the zip)

To prove the zip is self-contained, we unzip it into an empty temp folder. It holds the factory package, run factory dot py, five generated tasks, validation logs and docs. Each task uses the Harbor layout: instruction, task dot toml, Dockerfile, reference solution and hidden tests.

## 0:38.3 – 0:45.6  Live run: venv setup

Now a live run. We create a Python 3.13 environment and keep a copy of the zipped tasks for comparison.

## 0:45.6 – 1:08.2  Live run: python run_factory.py

Run factory dot py clones click and checks that the 8.5.1 tag resolves to our base commit. It scans the code, loads the feature spec catalog, and picks five novel, diverse tasks. Then it runs the full upstream suite in git worktrees, with and without each reference patch, so the fail-to-pass and pass-to-pass lists come from real results. Test runs are sped up.

## 1:08.2 – 1:23.7  Pinned commit + identical output

The base commit matches the tag, and the upstream suite passes: 2434 passed, zero failed. Compared with the zipped copy, all five regenerated task folders are byte-for-byte identical. Only the manifest timestamp changes.

## 1:23.7 – 1:36.4  Task 1: instruction.md

Here's task one, environment-variable interpolation in defaults. Instruction dot md is the only file the agent sees: the API, template syntax, acceptance criteria and edge cases.

## 1:36.4 – 1:45.8  Task 1: task.toml

Task dot toml records the base commit, the timeouts, and a separate verifier that only collects the agent's source tree, so editing the tests cannot help.

## 1:45.8 – 1:51.6  Task 1: hidden feature tests

The hidden tests cover fallbacks, escaped dollar signs, lists, prompts and help output.

## 1:51.6 – 2:01.0  Task 1: F2P/P2P counts + patch

That gives 27 fail-to-pass tests and 2435 pass-to-pass tests, and the reference patch adds 75 lines to click core.

## 2:01.0 – 2:08.8  Harbor 0.25 install

Now the real Harbor check, on the same fresh copy. We install Harbor 0.25 in its own environment.

## 2:08.8 – 2:18.0  harbor run -a nop -> 0.0

First the nop agent, which changes nothing. Docker builds the environment, the verifier runs the tests, and the mean reward is 0.0.

## 2:18.0 – 2:27.4  harbor run -a oracle -> 1.0

Then the oracle agent applies the reference solution. Same verifier, and the mean reward is 1.0. Docker builds and test runs are sped up.

## 2:27.4 – 2:39.6  Summary table, all 5 tasks

Across all five tasks, the validation logs agree: nop scores 0.0, oracle scores 1.0, and harbor lint is clean. Today's fresh run on task one matches.

## 2:39.6 – 2:53.8  Closing card: features + tech stack

Five tasks, five different subsystems: default resolution, cross-option validation, plugin discovery, terminal output and config files. The factory is reusable: add a spec and rerun. Thanks from team DinoTitans!
