"""Feature tests: ``click.config_file_option`` and ``click.load_config_file``."""

import json
import sys
import types

import pytest

import click
from click.testing import CliRunner


def make_cli(**config_kwargs):
    @click.command()
    @click.config_file_option(**config_kwargs)
    @click.option("--name", default="default-name", envvar="CF_NAME")
    @click.option("--count", type=int, default=1)
    @click.option("--log-level", default="info")
    @click.option("--tag", multiple=True)
    @click.option("--debug/--no-debug", default=False)
    def cli(name, count, log_level, tag, debug):
        click.echo(
            f"name={name} count={count!r} log_level={log_level}"
            f" tag={list(tag)} debug={debug}"
        )

    return cli


@pytest.fixture
def toml_file(tmp_path):
    path = tmp_path / "app.toml"
    path.write_text(
        'name = "from-file"\ncount = 7\nlog-level = "debug"\n'
        'tag = ["a", "b"]\ndebug = true\n'
    )
    return path


def test_values_from_toml_file(toml_file):
    result = CliRunner().invoke(make_cli(), ["--config", str(toml_file)])
    assert result.exit_code == 0, result.output
    assert result.output == (
        "name=from-file count=7 log_level=debug tag=['a', 'b'] debug=True\n"
    )


def test_without_config_uses_defaults():
    result = CliRunner().invoke(make_cli(), [])
    assert result.exit_code == 0, result.output
    assert result.output == (
        "name=default-name count=1 log_level=info tag=[] debug=False\n"
    )


def test_command_line_beats_env_beats_file(toml_file):
    cli = make_cli()
    runner = CliRunner()
    r = runner.invoke(cli, ["--config", str(toml_file)], env={"CF_NAME": "from-env"})
    assert "name=from-env " in r.output
    r = runner.invoke(
        cli,
        ["--config", str(toml_file), "--name", "from-cli"],
        env={"CF_NAME": "from-env"},
    )
    assert "name=from-cli " in r.output
    # Other values still come from the file.
    assert "count=7 " in r.output


def test_config_option_position_does_not_matter(toml_file):
    result = CliRunner().invoke(make_cli(), ["--count", "3", "--config", str(toml_file)])
    assert result.exit_code == 0, result.output
    assert "count=3 " in result.output
    assert "name=from-file " in result.output


def test_values_are_type_converted(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text('count = "42"\n')
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert "count=42 " in result.output


def test_invalid_value_in_file_reports_error(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text('count = "many"\n')
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 2
    assert "Invalid value for '--count'" in result.output


def test_json_file(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"name": "json-name", "log-level": "warn"}))
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 0, result.output
    assert "name=json-name " in result.output
    assert "log_level=warn " in result.output


def test_yaml_file_uses_safe_load(tmp_path, monkeypatch):
    fake = types.ModuleType("yaml")
    calls = []

    def safe_load(stream):
        calls.append(stream.read())
        return {"name": "yaml-name", "count": 5}

    fake.safe_load = safe_load
    monkeypatch.setitem(sys.modules, "yaml", fake)
    for suffix in (".yaml", ".yml"):
        path = tmp_path / f"c{suffix}"
        path.write_text("name: yaml-name\n")
        result = CliRunner().invoke(make_cli(), ["--config", str(path)])
        assert result.exit_code == 0, result.output
        assert "name=yaml-name count=5 " in result.output
    assert calls == ["name: yaml-name\n", "name: yaml-name\n"]


def test_yaml_without_pyyaml_is_clear_error(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "yaml", None)
    path = tmp_path / "c.yaml"
    path.write_text("name: x\n")
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 2
    assert "Invalid value for '--config'" in result.output
    assert "PyYAML" in result.output


def test_explicit_missing_file_is_error(tmp_path):
    missing = tmp_path / "nope.toml"
    result = CliRunner().invoke(make_cli(), ["--config", str(missing)])
    assert result.exit_code == 2
    assert f"Config file '{missing}' does not exist." in result.output


def test_missing_file_from_envvar_is_error(tmp_path):
    missing = tmp_path / "nope.toml"
    cli = make_cli(envvar="CF_CONFIG")
    result = CliRunner().invoke(cli, [], env={"CF_CONFIG": str(missing)})
    assert result.exit_code == 2
    assert "does not exist" in result.output


def test_config_path_from_envvar(toml_file):
    cli = make_cli(envvar="CF_CONFIG")
    result = CliRunner().invoke(cli, [], env={"CF_CONFIG": str(toml_file)})
    assert result.exit_code == 0, result.output
    assert "name=from-file " in result.output


def test_default_path_missing_is_ignored(tmp_path):
    cli = make_cli(default=str(tmp_path / "absent.toml"))
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0, result.output
    assert "name=default-name " in result.output


def test_default_path_present_is_loaded(toml_file):
    cli = make_cli(default=str(toml_file))
    result = CliRunner().invoke(cli, [])
    assert "name=from-file " in result.output


def test_custom_option_name(toml_file):
    cli = make_cli()

    @click.command()
    @click.config_file_option("-c", "--settings")
    @click.option("--name", default="d")
    def other(name):
        click.echo(name)

    result = CliRunner().invoke(other, ["-c", str(toml_file)])
    assert result.output == "from-file\n"
    assert CliRunner().invoke(cli, ["--settings", str(toml_file)]).exit_code == 2


def test_option_is_not_passed_to_callback(toml_file):
    @click.command()
    @click.config_file_option()
    def cli(**kwargs):
        click.echo(sorted(kwargs))

    assert CliRunner().invoke(cli, ["--config", str(toml_file)]).output == "[]\n"


def test_help_text():
    result = CliRunner().invoke(make_cli(), ["--help"])
    assert "--config FILE" in result.output
    assert "Read option defaults from a configuration file." in result.output


def test_section_selection(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text(
        '[project]\nname = "not-this"\n\n[tool.myapp]\nname = "from-section"\n'
    )
    cli = make_cli(section="tool.myapp")
    result = CliRunner().invoke(cli, ["--config", str(path)])
    assert result.exit_code == 0, result.output
    assert "name=from-section " in result.output


def test_missing_section_is_empty(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "x"\n')
    cli = make_cli(section="tool.myapp")
    result = CliRunner().invoke(cli, ["--config", str(path)])
    assert result.exit_code == 0, result.output
    assert "name=default-name " in result.output


def test_forced_format(tmp_path):
    path = tmp_path / "settings.conf"
    path.write_text('name = "forced"\n')
    cli = make_cli(format="toml")
    result = CliRunner().invoke(cli, ["--config", str(path)])
    assert "name=forced " in result.output


def test_unsupported_extension_is_error(tmp_path):
    path = tmp_path / "settings.ini"
    path.write_text("name = x\n")
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 2
    assert "Unsupported config file format" in result.output


def test_parse_error_is_reported(tmp_path):
    path = tmp_path / "bad.toml"
    path.write_text("name = = broken\n")
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 2
    assert f"Could not load config file '{path}':" in result.output


def test_non_table_top_level_is_error(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[1, 2]")
    result = CliRunner().invoke(make_cli(), ["--config", str(path)])
    assert result.exit_code == 2
    assert "Could not load config file" in result.output


def test_subcommand_tables_and_precedence_over_default_map(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text(
        'verbose = true\n\n[run-tests]\nworkers = 4\nfail-fast = true\n'
    )

    @click.group(context_settings={"default_map": {"run-tests": {"workers": 1,
                                                                 "suite": "unit"}}})
    @click.config_file_option()
    @click.option("--verbose", is_flag=True)
    def cli(verbose):
        click.echo(f"verbose={verbose}")

    @cli.command("run-tests")
    @click.option("--workers", type=int, default=0)
    @click.option("--fail-fast", is_flag=True)
    @click.option("--suite", default="all")
    def run_tests(workers, fail_fast, suite):
        click.echo(f"workers={workers} fail_fast={fail_fast} suite={suite}")

    result = CliRunner().invoke(cli, ["--config", str(path), "run-tests"])
    assert result.exit_code == 0, result.output
    assert result.output == "verbose=True\nworkers=4 fail_fast=True suite=unit\n"


def test_load_config_file_helper(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text(
        'log-level = "debug"\n[tool.app]\nmax-size = 3\n[tool.app.sub-cmd]\nx-y = 1\n'
    )
    data = click.load_config_file(path)
    assert data == {"log_level": "debug",
                    "tool": {"app": {"max_size": 3, "sub-cmd": {"x_y": 1}}}}
    assert click.load_config_file(str(path), section="tool.app") == {
        "max_size": 3,
        "sub-cmd": {"x_y": 1},
    }
    assert click.load_config_file(path, section="tool.missing") == {}


def test_load_config_file_helper_errors(tmp_path):
    bad = tmp_path / "c.txt"
    bad.write_text("x")
    with pytest.raises(ValueError):
        click.load_config_file(bad)
    with pytest.raises(ValueError):
        click.load_config_file(bad, format="ini")
    with pytest.raises(OSError):
        click.load_config_file(tmp_path / "missing.toml")
    scalar = tmp_path / "s.toml"
    scalar.write_text("tool = 1\n")
    with pytest.raises(ValueError):
        click.load_config_file(scalar, section="tool.app")
