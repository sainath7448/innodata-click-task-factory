# Feature: plugin subcommands discovered from entry points

The repository in `/app` is the [Click](https://github.com/pallets/click) library at
release 8.5.1. Implement the feature below in Click's source code (`/app/src/click`).

## Background

Applications such as `flask`, `pytest` and `datasette` let third-party packages
add subcommands. The usual mechanism is an
[entry point](https://packaging.python.org/en/latest/specifications/entry-points/)
group: a plugin package declares, for example,

```toml
[project.entry-points."myapp.commands"]
deploy = "myapp_deploy.cli:deploy"
```

and the host CLI should then offer `myapp deploy`. Click should support this
natively on `Group`.

## Required API

Add a keyword argument `entry_point_group: str | None = None` to
`click.Group.__init__`. It must also work through `@click.group(...)` and
`click.Group(name, ...)`. Store it as the public attribute `entry_point_group`.
`None` (the default) disables discovery, so existing behaviour does not change.

## Semantics

Discovery must use the standard library: `importlib.metadata.entry_points(group=...)`.

* **Names:** each entry point in the group becomes a subcommand whose name is
  the entry point's name. The object it points to is the command object.
* **Listing:** `Group.list_commands(ctx)` returns the sorted union of the
  explicitly registered commands and the plugin names, without duplicates.
* **Resolution:** `Group.get_command(ctx, name)` returns the registered command
  if there is one. Otherwise it loads the plugin. Otherwise it returns `None`,
  so unknown commands still fail with Click's normal "No such command" usage
  error.
* **Precedence:** a command registered on the group (with `add_command`,
  `@group.command` or `commands=`) wins over a plugin with the same name.
* **Lazy loading:** listing commands must not import plugin modules. A plugin
  module is imported only when its command is resolved with `get_command`,
  which also happens when it is invoked or when `--help` lists it.
* **Caching:** after a plugin command is loaded, later `get_command` calls on
  the same group return the same object.
* **Dynamic:** discovery happens at call time. A plugin distribution that
  becomes importable after the group was created (for example, its path is
  added to `sys.path`) shows up on the next `list_commands` or `get_command`.
  Only entry points in exactly the configured group are used.
* Plugin commands work like any other subcommand: they can be groups with
  their own subcommands, they work in `chain=True` groups, and `--help`
  lists them with their short help.
* If two distributions provide the same entry point name, the first one
  returned by `importlib.metadata` wins.

## Broken plugins

A broken plugin must never break the host CLI's `--help` or its other commands.
If loading an entry point raises any exception (an import error, a missing
attribute, and so on), or the loaded object is not a `click.Command` instance,
`get_command` returns a placeholder `click.Command` with that name:

* In the group's `--help` command list, its short help is exactly
  `Plugin failed to load.`
* Invoking it, with any arguments or options, fails with a
  `click.ClickException` (exit code 1) whose message starts with
  `Plugin command '<name>' could not be loaded: ` and continues with the reason:
  * For an exception while loading: `<ExceptionTypeName>: <exception message>`,
    for example `Plugin command 'broken' could not be loaded: RuntimeError: boom`.
  * For a non-command object: a description that contains the text
    `is not a click Command`.

## Constraints

* `import click` must not import any new modules. In particular, import
  `importlib.metadata` lazily, because the existing `tests/test_imports.py`
  allow-list must keep passing.
* Do not change the output of `to_info_dict()` for groups without
  `entry_point_group`.
* All existing tests must keep passing.
