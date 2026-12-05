"""Feature tests: environment-variable interpolation in parameter defaults."""

import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("CF_HOME", "/home/dino")
    monkeypatch.setenv("CF_EMPTY", "")
    monkeypatch.delenv("CF_UNSET", raising=False)
    return monkeypatch


def _run(cmd, args=(), **kwargs):
    result = CliRunner().invoke(cmd, list(args), **kwargs)
    assert result.exception is None or isinstance(result.exception, SystemExit), (
        result.output
    )
    return result


def test_option_default_braced_variable(env):
    @click.command()
    @click.option("--config", default="${CF_HOME}/config.toml", interpolate_default=True)
    def cli(config):
        click.echo(config)

    assert _run(cli).output == "/home/dino/config.toml\n"


def test_argument_default_is_interpolated(env):
    @click.command()
    @click.argument("path", default="${CF_HOME}/data", required=False,
                    interpolate_default=True)
    def cli(path):
        click.echo(path)

    assert _run(cli).output == "/home/dino/data\n"


def test_disabled_by_default_keeps_template(env):
    @click.command()
    @click.option("--config", default="${CF_HOME}/config.toml")
    def cli(config):
        click.echo(config)

    assert _run(cli).output == "${CF_HOME}/config.toml\n"


def test_unset_variable_expands_to_empty_string(env):
    @click.command()
    @click.option("--x", default="a${CF_UNSET}b", interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == "ab\n"


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("${CF_UNSET:-fallback}", "fallback"),
        ("${CF_EMPTY:-fallback}", "fallback"),
        ("${CF_HOME:-fallback}", "/home/dino"),
        ("${CF_UNSET:-}", ""),
        ("${CF_UNSET:-/var/lib/app}", "/var/lib/app"),
    ],
)
def test_fallback_syntax(env, template, expected):
    @click.command()
    @click.option("--x", default=template, interpolate_default=True)
    def cli(x):
        click.echo(repr(x))

    assert _run(cli).output == f"{expected!r}\n"


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("$$", "$"),
        ("cost: $$5", "cost: $5"),
        ("$$${CF_HOME}", "$/home/dino"),
        ("$CF_HOME", "$CF_HOME"),
        ("${", "${"),
        ("${1BAD}", "${1BAD}"),
        ("100$", "100$"),
    ],
)
def test_escape_and_unrecognized_patterns(env, template, expected):
    @click.command()
    @click.option("--x", default=template, interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == f"{expected}\n"


def test_multiple_references_in_one_string(env):
    @click.command()
    @click.option("--x", default="${CF_HOME}:${CF_UNSET:-u}:${CF_HOME}",
                  interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == "/home/dino:u:/home/dino\n"


def test_command_line_value_not_interpolated(env):
    @click.command()
    @click.option("--x", default="${CF_HOME}", interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli, ["--x", "${CF_HOME}"]).output == "${CF_HOME}\n"


def test_envvar_value_not_interpolated(env):
    env.setenv("CF_SOURCE", "${CF_HOME}/from-env")

    @click.command()
    @click.option("--x", default="${CF_HOME}", envvar="CF_SOURCE",
                  interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == "${CF_HOME}/from-env\n"


def test_callable_default_result_is_interpolated(env):
    @click.command()
    @click.option("--x", default=lambda: "${CF_HOME}/dyn", interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == "/home/dino/dyn\n"


def test_multiple_option_tuple_default(env):
    @click.command()
    @click.option("--inc", multiple=True, default=("${CF_HOME}/a", "${CF_UNSET:-b}"),
                  interpolate_default=True)
    def cli(inc):
        click.echo("|".join(inc))

    assert _run(cli).output == "/home/dino/a|b\n"


def test_non_string_default_untouched(env):
    @click.command()
    @click.option("--n", default=3, type=int, interpolate_default=True)
    def cli(n):
        click.echo(repr(n))

    assert _run(cli).output == "3\n"


def test_interpolated_value_is_type_converted(env):
    env.setenv("CF_PORT", "8080")

    @click.command()
    @click.option("--port", type=int, default="${CF_PORT}", interpolate_default=True)
    def cli(port):
        click.echo(repr(port))

    assert _run(cli).output == "8080\n"


def test_default_map_value_is_not_interpolated(env):
    @click.command()
    @click.option("--x", default="plain", interpolate_default=True)
    def cli(x):
        click.echo(x)

    result = _run(cli, default_map={"x": "${CF_HOME}/mapped"})
    assert result.output == "${CF_HOME}/mapped\n"


def test_prompt_default_is_interpolated(env):
    @click.command()
    @click.option("--name", prompt=True, default="${CF_HOME}", interpolate_default=True)
    def cli(name):
        click.echo(f"got={name}")

    result = _run(cli, input="\n")
    assert "[/home/dino]" in result.output
    assert "got=/home/dino" in result.output


def test_help_shows_raw_template(env):
    @click.command()
    @click.option("--config", default="${CF_HOME}/c.toml", show_default=True,
                  interpolate_default=True)
    def cli(config):
        pass

    out = _run(cli, ["--help"]).output
    assert "[default: ${CF_HOME}/c.toml]" in out
    assert "/home/dino" not in out


def test_get_default_call_flag(env):
    opt = click.Option(["--x"], default="${CF_HOME}", interpolate_default=True)
    ctx = click.Context(click.Command("c", params=[opt]))
    assert opt.get_default(ctx) == "/home/dino"
    assert opt.get_default(ctx, call=False) == "${CF_HOME}"
    assert opt.interpolate_default is True
    assert click.Option(["--y"]).interpolate_default is False


def test_environment_read_at_invocation_time(env):
    @click.command()
    @click.option("--x", default="${CF_LATE:-none}", interpolate_default=True)
    def cli(x):
        click.echo(x)

    assert _run(cli).output == "none\n"
    env.setenv("CF_LATE", "now")
    assert _run(cli).output == "now\n"
