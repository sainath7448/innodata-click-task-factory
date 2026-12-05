"""Feature tests: mutually exclusive options via ``Option(exclusive_with=...)``."""

import pytest

import click
from click.testing import CliRunner


def make_cli(**json_kwargs):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, exclusive_with="as_yaml",
                  **json_kwargs)
    @click.option("--yaml", "as_yaml", is_flag=True)
    @click.option("--verbose", is_flag=True)
    def cli(as_json, as_yaml, verbose):
        click.echo(f"json={as_json} yaml={as_yaml} verbose={verbose}")

    return cli


def test_conflict_is_usage_error():
    result = CliRunner().invoke(make_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Error: Option '--json' cannot be used together with '--yaml'." in (
        result.output
    )


def test_conflict_order_on_command_line_does_not_matter():
    result = CliRunner().invoke(make_cli(), ["--yaml", "--json"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--yaml'." in result.output


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], "json=False yaml=False verbose=False"),
        (["--json"], "json=True yaml=False verbose=False"),
        (["--yaml", "--verbose"], "json=False yaml=True verbose=True"),
        (["--json", "--verbose"], "json=True yaml=False verbose=True"),
    ],
)
def test_non_conflicting_usage_works(args, expected):
    result = CliRunner().invoke(make_cli(), args)
    assert result.exit_code == 0, result.output
    assert result.output == expected + "\n"


def test_relation_is_symmetric_when_declared_on_later_option():
    @click.command()
    @click.option("--token")
    @click.option("--token-file", exclusive_with="token")
    def cli(token, token_file):
        click.echo("ok")

    result = CliRunner().invoke(cli, ["--token-file", "f", "--token", "t"])
    assert result.exit_code == 2
    # Reported in declaration order: --token is declared first.
    assert "Option '--token' cannot be used together with '--token-file'." in (
        result.output
    )


def test_defaults_do_not_count_as_provided():
    @click.command()
    @click.option("--a", default="x", exclusive_with="b")
    @click.option("--b", default="y")
    def cli(a, b):
        click.echo(f"{a} {b}")

    result = CliRunner().invoke(cli, ["--b", "z"])
    assert result.exit_code == 0, result.output
    assert result.output == "x z\n"


def test_default_map_does_not_count_as_provided():
    @click.command()
    @click.option("--a", exclusive_with="b")
    @click.option("--b")
    def cli(a, b):
        click.echo(f"{a} {b}")

    result = CliRunner().invoke(cli, ["--b", "z"], default_map={"a": "m"})
    assert result.exit_code == 0, result.output
    assert result.output == "m z\n"


def test_environment_variable_counts_as_provided():
    @click.command()
    @click.option("--a", envvar="MX_A", exclusive_with="b")
    @click.option("--b")
    def cli(a, b):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--b", "1"], env={"MX_A": "2"})
    assert result.exit_code == 2
    assert "cannot be used together with" in result.output
    assert "ran" not in result.output


def test_explicit_false_flag_counts_as_provided():
    @click.command()
    @click.option("--color/--no-color", default=None, exclusive_with="plain")
    @click.option("--plain", is_flag=True)
    def cli(color, plain):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--no-color", "--plain"])
    assert result.exit_code == 2
    assert "Option '--color' cannot be used together with '--plain'." in result.output


def test_multiple_names_and_groups_of_three():
    @click.command()
    @click.option("--json", "fmt_json", is_flag=True,
                  exclusive_with=("fmt_yaml", "fmt_toml"))
    @click.option("--yaml", "fmt_yaml", is_flag=True, exclusive_with=["fmt_toml"])
    @click.option("--toml", "fmt_toml", is_flag=True)
    def cli(fmt_json, fmt_yaml, fmt_toml):
        click.echo("ok")

    runner = CliRunner()
    r = runner.invoke(cli, ["--toml", "--yaml"])
    assert r.exit_code == 2
    assert "Option '--yaml' cannot be used together with '--toml'." in r.output
    r = runner.invoke(cli, ["--toml", "--json"])
    assert "Option '--json' cannot be used together with '--toml'." in r.output
    r = runner.invoke(cli, ["--toml", "--json", "--yaml"])
    assert "Option '--json' cannot be used together with '--yaml'." in r.output
    assert runner.invoke(cli, ["--toml"]).exit_code == 0


def test_callback_not_invoked_on_conflict():
    called = []

    @click.command()
    @click.option("--a", is_flag=True, exclusive_with="b")
    @click.option("--b", is_flag=True)
    def cli(a, b):
        called.append(True)

    CliRunner().invoke(cli, ["--a", "--b"])
    assert called == []


def test_short_and_long_names_in_message():
    @click.command()
    @click.option("-q", "--quiet", is_flag=True, exclusive_with="verbose")
    @click.option("-v", "--verbose", is_flag=True)
    def cli(quiet, verbose):
        pass

    result = CliRunner().invoke(cli, ["-qv"])
    assert result.exit_code == 2
    assert "Option '-q' / '--quiet' cannot be used together with '-v' / '--verbose'." in (
        result.output
    )


def test_works_on_group_options():
    @click.group()
    @click.option("--local", is_flag=True, exclusive_with="remote")
    @click.option("--remote", is_flag=True)
    def grp(local, remote):
        pass

    @grp.command()
    def sub():
        click.echo("sub ran")

    result = CliRunner().invoke(grp, ["--local", "--remote", "sub"])
    assert result.exit_code == 2
    assert "Option '--local' cannot be used together with '--remote'." in (
        result.output
    )
    assert "sub ran" not in result.output
    ok = CliRunner().invoke(grp, ["--remote", "sub"])
    assert ok.output == "sub ran\n"


def test_attribute_normalized_to_tuple():
    assert click.Option(["--a"], exclusive_with="b").exclusive_with == ("b",)
    assert click.Option(["--a"], exclusive_with=["b", "c"]).exclusive_with == (
        "b",
        "c",
    )
    assert click.Option(["--a"]).exclusive_with == ()


def test_self_reference_rejected():
    with pytest.raises(ValueError):
        click.Option(["--a"], exclusive_with="a")


def test_unknown_name_rejected_when_parsing():
    @click.command()
    @click.option("--a", exclusive_with="missing")
    def cli(a):
        pass

    with pytest.raises(ValueError, match="missing"):
        cli.main([], standalone_mode=False)


def test_shell_completion_not_blocked():
    # Resilient parsing (used by shell completion) must not fail on conflicts.
    @click.command()
    @click.option("--a", is_flag=True, exclusive_with="b")
    @click.option("--b", is_flag=True)
    def cli(a, b):
        pass

    ctx = cli.make_context("cli", ["--a", "--b"], resilient_parsing=True)
    assert ctx.params == {"a": True, "b": True}
