# Feature: environment-variable interpolation in parameter defaults

The repository in `/app` is the [Click](https://github.com/pallets/click) library at
release 8.5.1. Implement the feature below in Click's source code (`/app/src/click`).

## Background

CLI authors often want defaults that depend on the user's environment, such as
`--config` defaulting to `${HOME}/.myapp/config.toml`, or `--cache-dir`
defaulting to `${XDG_CACHE_HOME:-/tmp}/myapp`. Today they need a callable
default and have to parse the template themselves. Click should support this
as an opt-in on every parameter.

## Required API

Add a new keyword argument `interpolate_default: bool = False` to
`click.Parameter.__init__`. Because `click.Option` and `click.Argument` forward
extra keyword arguments to `Parameter`, it must work with the
`@click.option(...)` and `@click.argument(...)` decorators and with the
`click.Option(...)` and `click.Argument(...)` constructors. Store the value on the
instance as the public attribute `interpolate_default`.

When `interpolate_default=True` and the parameter's own `default` is used, the
default is expanded with values from `os.environ`, using this template syntax:

| Template | Result |
| --- | --- |
| `${NAME}` | The value of the environment variable `NAME`, or the empty string if `NAME` is unset. |
| `${NAME:-fallback}` | The value of `NAME` if it is set and non-empty, otherwise the literal text `fallback`. The fallback may be empty (`${NAME:-}`) and may contain any character except `}`. |
| `$$` | A single literal `$`. |

* `NAME` must match `[A-Za-z_][A-Za-z0-9_]*`.
* Any other `$` is left as it is. This includes `$NAME` without braces, a lone
  `$` at the end of a string, an unterminated `${`, and `${1BAD}` (an invalid name).
* A string may hold several references, and they are all expanded.
* Read the environment each time the default is resolved, not once at
  decoration time.

## Which values are expanded

* String defaults.
* Every string item of a `list` or `tuple` default, for example with
  `multiple=True` or `nargs`. Items that are not strings stay as they are,
  and the container keeps its type.
* The return value of a callable default, after Click calls it.
* Any other default (`int`, `None`, and so on) stays as it is.
* After expansion, the value goes through normal type conversion. For example,
  `type=int, default="${PORT}"` gives an `int`.

These values are never expanded:

* Values given on the command line.
* Values read from an environment variable through `envvar=` or auto-envvar.
* Values taken from `Context.default_map`.

## Where the expanded value is used

* `Parameter.get_default(ctx)` (with `call=True`, the default) returns the
  expanded value. `get_default(ctx, call=False)` returns the raw, unexpanded
  template. `click.Option.get_default` must behave the same way.
* The value passed to the command callback uses the expanded default.
* An interactive prompt (`prompt=True`) shows and uses the expanded default.
* `--help` with `show_default=True` shows the raw template, such as
  `[default: ${HOME}/c.toml]`, and not the expanded value.

## Constraints

* The default is `interpolate_default=False`, so existing behaviour does not
  change: templates stay literal unless the parameter opts in.
* Do not change the output of any `to_info_dict()` method.
* `import click` must not import any new modules. The existing
  `tests/test_imports.py` allow-list must keep passing.
* All existing tests must keep passing.

## Example

```python
@click.command()
@click.option("--config", default="${HOME}/.app/config.toml", interpolate_default=True,
              show_default=True)
@click.option("--cache", default="${XDG_CACHE_HOME:-/tmp}/app", interpolate_default=True)
def cli(config, cache):
    click.echo(config)
    click.echo(cache)
```

With `HOME=/home/dino` and `XDG_CACHE_HOME` unset, this prints
`/home/dino/.app/config.toml` and `/tmp/app`.
