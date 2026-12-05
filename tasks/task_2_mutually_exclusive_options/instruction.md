# Feature: mutually exclusive options

The repository in `/app` is the [Click](https://github.com/pallets/click) library at
release 8.5.1. Implement the feature below in Click's source code (`/app/src/click`).

## Background

Many CLIs have options that must not be combined, such as `--json` and
`--yaml`, `--token` and `--token-file`, or `--quiet` and `--verbose`. Today
every application has to write its own check, and the error messages are not
consistent. Click should support this declaratively.

## Required API

Add a keyword argument `exclusive_with` to `click.Option.__init__`, so that it
also works through `@click.option(...)`:

```python
exclusive_with: str | collections.abc.Sequence[str] | None = None
```

* The value names other options **of the same command** by their parameter
  `name`: the Python identifier that the callback receives, such as `as_yaml`
  for `@click.option("--yaml", "as_yaml")` or `token_file` for `--token-file`.
* Normalize the value and store it on the option as the public attribute
  `exclusive_with`, a `tuple[str, ...]`. A single string `"b"` becomes `("b",)`,
  a list becomes a tuple, and `None` becomes `()`.
* An option that names itself in `exclusive_with` raises `ValueError` when the
  `Option` is constructed.

## Semantics

* The relation is **symmetric**. If option A declares `exclusive_with="b"`,
  then A and B cannot be used together, no matter which of the two declares it.
* An option counts as **used** only if its value came from the command line
  (`ParameterSource.COMMANDLINE`) or from an environment variable
  (`ParameterSource.ENVIRONMENT`). Values from `default`, `default_map` or a
  prompt do not count.
* An explicitly passed boolean flag counts as used even if its value is false.
  For example, `--no-color` counts for `--color/--no-color`.
* If two mutually exclusive options are both used, the command fails with a
  `click.UsageError` (exit code 2 in standalone mode). The message has exactly
  this form:

  ```
  Option {first} cannot be used together with {second}.
  ```

  `{first}` and `{second}` are the values of `Parameter.get_error_hint(ctx)` for
  the two options, for example `'--json'` or `'-q' / '--quiet'`. So the full
  output contains, for example,
  `Error: Option '--json' cannot be used together with '--yaml'.`
* **Which pair is reported:** use the declaration order of the command's
  parameters, not the command-line order. `{first}` is the earliest-declared
  used option that has a used conflicting partner. `{second}` is the
  earliest-declared of its used conflicting partners.
* The check runs after all of the command's parameters are parsed and
  processed, and before the command callback is invoked. So the callback, and
  any subcommand of a group, never runs when there is a conflict.
* It works on any `Command`, including the options of a `click.Group`.
* An option may list several names, and several options can form a mutually
  exclusive set (for example json/yaml/toml, declared pairwise).
* If `exclusive_with` names an option that does not exist on the command,
  raise `ValueError` when the command parses its arguments. The message must
  contain the unknown name.
* During resilient parsing (`ctx.resilient_parsing`, used by shell completion)
  no conflict error is raised.

## Constraints

* Do not change the output of any `to_info_dict()` method or of `--help`.
* Existing behaviour is unchanged for options without `exclusive_with`, and
  all existing tests must keep passing.

## Example

```python
@click.command()
@click.option("--json", "as_json", is_flag=True, exclusive_with="as_yaml")
@click.option("--yaml", "as_yaml", is_flag=True)
def cli(as_json, as_yaml): ...
```

`cli --yaml --json` exits with code 2 and prints
`Error: Option '--json' cannot be used together with '--yaml'.`
