"""Feature tests: ``click.spinner`` and its integration with ``click.echo``."""

import io
import threading

import pytest

import click
from click.testing import CliRunner

CLEAR = "\r\033[K"


class TTY(io.StringIO):
    def isatty(self):
        return True


def test_public_api_exported():
    assert callable(click.spinner)
    assert isinstance(click.spinner("x", file=io.StringIO()), click.Spinner)


def test_non_tty_writes_label_once():
    out = io.StringIO()
    with click.spinner("Working", file=out, interval=None) as sp:
        sp.step()
        sp.step()
    assert out.getvalue() == "Working\n"
    assert sp.is_animated is False


def test_non_tty_done_message_and_echo_passthrough():
    out = io.StringIO()
    with click.spinner("Working", file=out, done_message="Done."):
        click.echo("line 1", file=out)
        click.echo("line 2", file=out)
    assert out.getvalue() == "Working\nline 1\nline 2\nDone.\n"


def test_non_tty_without_label_writes_nothing():
    out = io.StringIO()
    with click.spinner(file=out):
        pass
    assert out.getvalue() == ""


def test_tty_initial_frame_and_steps():
    out = TTY()
    with click.spinner("Working", file=out, interval=None) as sp:
        assert sp.is_animated is True
        assert out.getvalue() == "\r| Working"
        sp.step()
        assert out.getvalue() == "\r| Working\r/ Working"
        assert sp.frame_index == 1
    assert out.getvalue() == "\r| Working\r/ Working" + CLEAR


def test_tty_frames_wrap_around_and_custom_frames():
    out = TTY()
    with click.spinner(file=out, frames=["a", "bb"], interval=None) as sp:
        sp.step()
        sp.step()
        assert sp.frame_index == 0
    assert out.getvalue() == "\ra\rbb\ra" + CLEAR


def test_tty_echo_clears_and_redraws():
    out = TTY()
    with click.spinner("Working", file=out, interval=None):
        click.echo("hello", file=out)
    assert out.getvalue() == "\r| Working" + CLEAR + "hello\n" + "\r| Working" + CLEAR


def test_tty_spinner_echo_method():
    out = TTY()
    with click.spinner("W", file=out, interval=None) as sp:
        sp.step()
        sp.echo("msg")
    assert out.getvalue() == "\r| W\r/ W" + CLEAR + "msg\n\r/ W" + CLEAR


def test_echo_to_other_stream_is_not_affected():
    out = TTY()
    other = io.StringIO()
    with click.spinner("W", file=out, interval=None):
        click.echo("elsewhere", file=other)
    assert other.getvalue() == "elsewhere\n"
    assert out.getvalue() == "\r| W" + CLEAR


def test_echo_after_exit_is_plain():
    out = TTY()
    with click.spinner("W", file=out, interval=None):
        pass
    before = out.getvalue()
    click.echo("after", file=out)
    assert out.getvalue() == before + "after\n"


def test_update_label():
    out = TTY()
    with click.spinner("one", file=out, interval=None) as sp:
        sp.update("two")
        assert sp.label == "two"
    assert out.getvalue() == "\r| one\r| two" + CLEAR


def test_tty_done_message():
    out = TTY()
    with click.spinner("W", file=out, interval=None, done_message="ok"):
        pass
    assert out.getvalue() == "\r| W" + CLEAR + "ok\n"


def test_fail_message_on_exception_and_exception_propagates():
    out = TTY()
    with pytest.raises(KeyError):
        with click.spinner("W", file=out, interval=None, done_message="ok",
                           fail_message="failed"):
            raise KeyError("x")
    assert out.getvalue() == "\r| W" + CLEAR + "failed\n"


def test_no_fail_message_on_exception_by_default():
    out = io.StringIO()
    with pytest.raises(ValueError):
        with click.spinner("W", file=out, done_message="ok"):
            raise ValueError
    assert out.getvalue() == "W\n"


def test_background_animation_thread():
    started = threading.Event()

    class Recording(TTY):
        def write(self, s):
            if s.startswith("\r/"):
                started.set()
            return super().write(s)

    out = Recording()
    with click.spinner("bg", file=out, interval=0.01):
        assert started.wait(2), "spinner did not animate"
    value = out.getvalue()
    assert value.startswith("\r| bg\r/ bg")
    assert value.endswith(CLEAR)
    # The animation thread is stopped when the block exits.
    threading.Event().wait(0.05)
    assert out.getvalue() == value


def test_nested_spinners_rejected():
    out = io.StringIO()
    with click.spinner("a", file=out):
        with pytest.raises(RuntimeError):
            with click.spinner("b", file=out):
                pass
    # After the outer one exits a new spinner can start.
    with click.spinner("c", file=out):
        pass
    assert out.getvalue() == "a\nc\n"


def test_spinner_object_is_single_use():
    out = io.StringIO()
    sp = click.spinner("a", file=out)
    with sp:
        pass
    with pytest.raises(RuntimeError):
        with sp:
            pass


@pytest.mark.parametrize("frames", ["", []])
def test_empty_frames_rejected(frames):
    with pytest.raises(ValueError):
        click.spinner(frames=frames, file=io.StringIO())


@pytest.mark.parametrize("interval", [0, -1])
def test_bad_interval_rejected(interval):
    with pytest.raises(ValueError):
        click.spinner(interval=interval, file=io.StringIO())


def test_inside_command_with_cli_runner_defaults_to_stdout():
    @click.command()
    def cli():
        with click.spinner("Crunching", done_message="All done."):
            click.echo("step 1")
            click.echo("warn", err=True)
            click.echo("step 2")

    result = CliRunner().invoke(cli)
    assert result.exit_code == 0, result.output
    assert result.stdout == "Crunching\nstep 1\nstep 2\nAll done.\n"
    assert result.stderr == "warn\n"
