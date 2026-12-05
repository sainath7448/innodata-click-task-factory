# Feature: configuration-file defaults (`click.config_file_option`)

The repository in `/app` is the [Click](https://github.com/pallets/click) library at
release 8.5.1. Implement the feature below in Click's source code (`/app/src/click`).

## Background

Click already resolves a parameter's value in this order: command line, then
environment variable (`envvar`), then `Context.default_map`, then `default`.
Applications want to fill the default map from a config file, so that the
order becomes **CLI > env > config file > default**. Today every application
writes this glue code itself. Add a reusable helper and a pre-configured
option.

## Required API

Export both of these from the top-level `click` package.

### `click.load_config_file(path, format=None, section=None) -> dict`

Defined in `click.utils`.

* `path`: a `str` or `os.PathLike`.
* `format`: `"toml"`, `"yaml"`, `"json"` or `None`. With `None`, detect the
  format from the file extension, case-insensitively: `.toml` is TOML, `.yaml`
  and `.yml` are YAML, `.json` is JSON. Any other extension raises
  `ValueError` with a message that contains `Unsupported config file format`.
  An unknown explicit `format` also raises `ValueError`.
* TOML is parsed with the standard-library `tomllib`. JSON is parsed with `json`.
* YAML is parsed with `yaml.safe_load` from PyYAML, imported lazily when a YAML
  file is loaded. If PyYAML cannot be imported, raise `ValueError` with a
  message that contains `PyYAML`. An empty YAML document is an empty table.
* A parse error of any format raises `ValueError`.
* A file that cannot be opened raises `OSError` and is not wrapped.
* If the top-level value is not a mapping (for example, a JSON list), raise
  `ValueError`.
* `section` is an optional dotted path of tables, such as `"tool.myapp"`.
  Descend into it and return only that table. If a part of the path is missing,
  return `{}`. If a part of the path exists but is not a mapping, raise
  `ValueError`.
* **Key normalization:** for every key whose value is *not* a mapping, replace
  `-` with `_`, so that `log-level` becomes `log_level`. This applies at every
  nesting level. Keys whose value *is* a mapping are kept exactly as they are,
  because they name subcommands such as `run-tests`. Their contents are
  normalized recursively.
* Return a plain `dict` that can be used as `Context.default_map`.

### `click.config_file_option(*param_decls, section=None, format=None, **kwargs)`

A decorator defined in `click.decorators`, like `click.help_option` and
`click.version_option`.

* If no `param_decls` are given, the option is `"--config"`.
* Defaults, which callers can override through `kwargs`:
  `type=click.Path(dir_okay=False)` (so the help shows `--config FILE`),
  `expose_value=False`, `is_eager=True`, and
  `help="Read option defaults from a configuration file."`. Other `kwargs`,
  such as `envvar` and `default`, go to `click.option`.
* When a path is provided, load it with `load_config_file(path, format=format,
  section=section)` and **deep-merge** the result into `ctx.default_map`.
  Values from the file override keys already in `ctx.default_map`, for example
  from `context_settings`. Nested mappings are merged recursively, so keys that
  only exist in the existing map are kept.
* Because the option is eager and writes `ctx.default_map`, the effective order
  is CLI > env > config file > `default`. This holds wherever `--config`
  appears on the command line. Values from the file are converted and validated
  by each parameter's type as usual, so an invalid value fails with Click's
  normal "Invalid value for '--count'" error. A nested table provides the
  defaults of the subcommand with that name.
* **Missing files:** if the path came from the option's own `default` (or
  `default_map`) and the file does not exist, skip it silently. If the path was
  given on the command line or through an environment variable and the file does
  not exist, fail with `click.BadParameter` (exit code 2) with the message
  `Config file '<path>' does not exist.`
* **Load errors:** any `ValueError` or `OSError` from `load_config_file` becomes
  a `click.BadParameter` for the option with the message
  `Could not load config file '<path>': <original error message>`.
* When the value is `None` or `ctx.resilient_parsing` is set, do nothing.

## Constraints

* `import click` must not import any new modules. Import `tomllib`, `json` and
  `yaml` lazily, because the existing `tests/test_imports.py` allow-list must
  keep passing.
* Do not add PyYAML as a dependency.
* All existing tests must keep passing.

## Example

```python
@click.group()
@click.config_file_option(section="tool.myapp", envvar="MYAPP_CONFIG")
@click.option("--log-level", default="info")
def cli(log_level): ...
```

With a `pyproject.toml` that contains `[tool.myapp]` and `log-level = "debug"`,
`cli --config pyproject.toml` uses `debug`, and `cli --config pyproject.toml
--log-level warn` uses `warn`.
