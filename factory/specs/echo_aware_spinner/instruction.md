# Feature: `click.spinner` that cooperates with `click.echo`

The repository in `/app` is the [Click](https://github.com/pallets/click) library at
release 8.5.1. Implement the feature below in Click's source code (`/app/src/click`)
using only the standard library (no `rich`).

## Background

`click.progressbar` needs a known length. Many long-running commands, such as
network calls or waiting on a lock, only need an activity indicator. They also
need to print log lines while the indicator runs, without the animation
garbling them. Add a spinner that integrates with `click.echo`.

## Required API

Export both of these from the top-level `click` package (`click.spinner` and
`click.Spinner`). They are defined in `click.termui`.

```python
def spinner(
    label: str | None = None,
    *,
    frames: str | Sequence[str] = "|/-\\",
    interval: float | None = 0.1,
    file: TextIO | None = None,
    done_message: str | None = None,
    fail_message: str | None = None,
) -> Spinner: ...
```

`Spinner` takes the same arguments. Instances are context managers
(`with click.spinner(...) as sp:`). `__enter__` returns the spinner.

Public attributes and methods of `Spinner`:

* `label`, `frames` (a list of the frames), `interval`, `file`,
  `done_message`, `fail_message`.
* `is_animated: bool`: `True` if `file` is an interactive terminal
  (`file.isatty()` returns true).
* `frame_index: int`: the index of the current frame, starting at `0`.
* `step()`: advances `frame_index` by one, wrapping around, and redraws when
  animated. It does nothing when the spinner is not active (not entered, or
  already exited).
* `update(label)`: replaces the label, and redraws when animated and active.
* `echo(message=None, nl=True)`: a shortcut for `click.echo(message, file=sp.file, nl=nl)`.

## Validation

* `frames` that are empty (`""` or `[]`) raise `ValueError`.
* An `interval` of `0` or less raises `ValueError`. `None` is allowed.
* `file=None` means Click's default text stdout.

## Output protocol (exact bytes matter)

Let `CLEAR = "\r\033[K"`, and let `LINE` be `f"{frame} {label}"`, or just
`frame` when there is no label.

**When animated (the file is a TTY):**

* On enter, write `"\r" + LINE` with the first frame.
* Each redraw (from `step()`, `update()` or the background thread) writes
  `"\r" + LINE` with the current frame.
* If `interval` is not `None`, a daemon thread calls `step()` every `interval`
  seconds while the spinner is active. The thread must be stopped and joined
  before `__exit__` returns, so nothing is written after exit. With
  `interval=None` there is no thread, and frames advance only through `step()`.
* On exit, write `CLEAR`, then `done_message + "\n"` if the block finished
  without an exception and `done_message` is not `None`, or
  `fail_message + "\n"` if the block raised and `fail_message` is not `None`.
* Exceptions are never suppressed.

**When not animated (not a TTY, for example a pipe, a file, or `CliRunner`):**

* On enter, write `label + "\n"` once if there is a label, otherwise nothing.
* `step()` and `update()` write nothing.
* On exit, write the same `done_message` / `fail_message` lines as above, but
  with no `CLEAR`.

Flush the file after every write.

## Integration with `click.echo`

While a spinner is active, any `click.echo(...)` call that writes to the
spinner's stream must not corrupt the spinner line. This includes
`click.secho`, and `sp.echo`, which is implemented with `click.echo`. The
call targets the spinner's stream when the `file` passed to `echo` is the
spinner's `file` object, or when `echo` uses default stdout and the spinner
was also created with the default stdout.

* When animated, write `CLEAR`, then the message exactly as `echo` would
  normally write it, then redraw `"\r" + LINE`. For example, `echo("hello")`
  while showing `| Working` produces `"\r\033[K" + "hello\n" + "\r| Working"`.
* When not animated, `echo` writes exactly what it normally would.
* `echo` to any other stream (another file object, or `err=True` when the
  spinner is on stdout) is unaffected.
* After the spinner exits, `echo` behaves exactly as before.

## Other rules

* Only one spinner can be active at a time. Entering a second spinner while
  one is active raises `RuntimeError`. After the first one exits, a new
  spinner can be started.
* A `Spinner` object can only be entered once. Entering it again raises
  `RuntimeError`.
* `import click` must not import any new modules. The existing
  `tests/test_imports.py` allow-list must keep passing (for example,
  `threading` is allowed, `time` is not).
* `click.echo` behaviour when no spinner is active must not change, and all
  existing tests must keep passing.

## Example

```python
with click.spinner("Syncing", done_message="Synced.") as sp:
    for item in items:
        sync(item)
        click.echo(f"synced {item}")
```
