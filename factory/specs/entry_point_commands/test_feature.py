"""Feature tests: plugin subcommand discovery via ``Group(entry_point_group=...)``."""

import sys
import textwrap
import uuid

import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def plugins(tmp_path, monkeypatch):
    """Install fake distributions on ``sys.path`` that expose entry points.

    Returns a function ``install(group, {name: "module:attr"}, modules)`` where
    ``modules`` maps module names to their source code.
    """
    created_modules = []

    def install(group, entry_points, modules=None, dist="fakeplugin"):
        site = tmp_path / uuid.uuid4().hex
        site.mkdir()
        info = site / f"{dist}-1.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {dist}\nVersion: 1.0\n"
        )
        lines = [f"[{group}]"] + [f"{k} = {v}" for k, v in entry_points.items()]
        (info / "entry_points.txt").write_text("\n".join(lines) + "\n")

        for mod_name, source in (modules or {}).items():
            (site / f"{mod_name}.py").write_text(textwrap.dedent(source))
            created_modules.append(mod_name)

        monkeypatch.syspath_prepend(str(site))
        return site

    yield install

    for name in created_modules:
        sys.modules.pop(name, None)


HELLO = """
import click

@click.command(help="Say hello from a plugin.")
@click.option("--name", default="world")
def hello(name):
    click.echo(f"hello {name}")
"""


def _group(**kwargs):
    @click.group(**kwargs)
    def cli():
        pass

    @cli.command()
    def builtin():
        """A built-in command."""
        click.echo("builtin ran")

    return cli


def test_plugin_command_is_invocable(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_hello:hello"}, {"cf_plug_hello": HELLO})
    cli = _group(entry_point_group=group)

    result = CliRunner().invoke(cli, ["hello", "--name", "dino"])
    assert result.exit_code == 0, result.output
    assert result.output == "hello dino\n"


def test_entry_point_name_is_command_name(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"greet": "cf_plug_greet:hello"}, {"cf_plug_greet": HELLO})
    cli = _group(entry_point_group=group)

    result = CliRunner().invoke(cli, ["greet"])
    assert result.output == "hello world\n"
    assert CliRunner().invoke(cli, ["hello"]).exit_code == 2


def test_list_commands_merges_and_sorts(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(
        group,
        {"zeta": "cf_plug_ls:hello", "alpha": "cf_plug_ls:hello"},
        {"cf_plug_ls": HELLO},
    )
    cli = _group(entry_point_group=group)
    ctx = click.Context(cli)
    assert cli.list_commands(ctx) == ["alpha", "builtin", "zeta"]


def test_listing_does_not_import_plugin(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"lazy": "cf_plug_lazy:hello"}, {"cf_plug_lazy": HELLO})
    cli = _group(entry_point_group=group)
    ctx = click.Context(cli)

    assert "lazy" in cli.list_commands(ctx)
    assert "cf_plug_lazy" not in sys.modules
    cmd = cli.get_command(ctx, "lazy")
    assert isinstance(cmd, click.Command)
    assert "cf_plug_lazy" in sys.modules


def test_help_lists_plugins_with_short_help(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_help:hello"}, {"cf_plug_help": HELLO})
    cli = _group(entry_point_group=group)

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "builtin  A built-in command." in result.output
    assert "hello    Say hello from a plugin." in result.output


def test_registered_command_takes_precedence(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"builtin": "cf_plug_prec:hello"}, {"cf_plug_prec": HELLO})
    cli = _group(entry_point_group=group)

    result = CliRunner().invoke(cli, ["builtin"])
    assert result.output == "builtin ran\n"
    ctx = click.Context(cli)
    assert cli.list_commands(ctx).count("builtin") == 1


def test_loaded_command_is_cached(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_cache:hello"}, {"cf_plug_cache": HELLO})
    cli = _group(entry_point_group=group)
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "hello") is cli.get_command(ctx, "hello")


def test_plugins_installed_later_are_discovered(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    cli = _group(entry_point_group=group)
    ctx = click.Context(cli)
    assert cli.list_commands(ctx) == ["builtin"]
    assert cli.get_command(ctx, "late") is None

    plugins(group, {"late": "cf_plug_late:hello"}, {"cf_plug_late": HELLO})
    assert cli.list_commands(ctx) == ["builtin", "late"]
    assert cli.get_command(ctx, "late") is not None


def test_unknown_command_still_errors(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_unk:hello"}, {"cf_plug_unk": HELLO})
    cli = _group(entry_point_group=group)
    result = CliRunner().invoke(cli, ["nope"])
    assert result.exit_code == 2
    assert "No such command 'nope'" in result.output


def test_other_groups_are_ignored(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(f"{group}.other", {"hello": "cf_plug_other:hello"},
            {"cf_plug_other": HELLO})
    cli = _group(entry_point_group=group)
    assert cli.list_commands(click.Context(cli)) == ["builtin"]


def test_no_entry_point_group_means_no_discovery(plugins):
    cli = _group()
    assert cli.entry_point_group is None
    assert cli.list_commands(click.Context(cli)) == ["builtin"]


def test_import_error_gives_placeholder(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(
        group,
        {"broken": "cf_plug_broken:cmd"},
        {"cf_plug_broken": "raise RuntimeError('boom')\n"},
    )
    cli = _group(entry_point_group=group)
    runner = CliRunner()

    help_result = runner.invoke(cli, ["--help"])
    assert help_result.exit_code == 0
    assert "broken   Plugin failed to load." in help_result.output

    result = runner.invoke(cli, ["broken", "--anything", "x"])
    assert result.exit_code == 1
    assert (
        "Error: Plugin command 'broken' could not be loaded: RuntimeError: boom"
        in result.output
    )


def test_missing_attribute_gives_placeholder(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"ghost": "cf_plug_ghost:nothing"}, {"cf_plug_ghost": "x = 1\n"})
    cli = _group(entry_point_group=group)
    result = CliRunner().invoke(cli, ["ghost"])
    assert result.exit_code == 1
    assert "Plugin command 'ghost' could not be loaded: AttributeError" in (
        result.output
    )


def test_non_command_object_gives_placeholder(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(
        group,
        {"notcmd": "cf_plug_notcmd:func"},
        {"cf_plug_notcmd": "def func():\n    pass\n"},
    )
    cli = _group(entry_point_group=group)
    result = CliRunner().invoke(cli, ["notcmd"])
    assert result.exit_code == 1
    assert "Plugin command 'notcmd' could not be loaded:" in result.output
    assert "is not a click Command" in result.output


def test_plugin_group_with_subcommands(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    source = """
    import click

    @click.group()
    def db():
        "Database tools."

    @db.command()
    def migrate():
        click.echo("migrated")
    """
    plugins(group, {"db": "cf_plug_db:db"}, {"cf_plug_db": source})
    cli = _group(entry_point_group=group)
    result = CliRunner().invoke(cli, ["db", "migrate"])
    assert result.exit_code == 0, result.output
    assert result.output == "migrated\n"


def test_works_with_chain_mode(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_chain:hello"}, {"cf_plug_chain": HELLO})
    cli = _group(entry_point_group=group, chain=True)
    result = CliRunner().invoke(cli, ["hello", "builtin", "hello", "--name", "x"])
    assert result.exit_code == 0, result.output
    assert result.output == "hello world\nbuiltin ran\nhello x\n"


def test_group_class_constructor_accepts_parameter(plugins):
    group = f"cf.{uuid.uuid4().hex}"
    plugins(group, {"hello": "cf_plug_ctor:hello"}, {"cf_plug_ctor": HELLO})
    cli = click.Group("cli", entry_point_group=group)
    assert cli.entry_point_group == group
    result = CliRunner().invoke(cli, ["hello"])
    assert result.output == "hello world\n"
