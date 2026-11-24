# Add mutually exclusive options to Click (`conflicts_with`)

The repository at `/app` is Click (Python). Let an option declare that it **cannot be
used together** with other parameters of the same command. This is a new, opt-in
feature; nothing changes for applications that do not use it.

## API

* `click.Option` (and therefore `@click.option`) accepts a new keyword argument
  `conflicts_with`: a parameter name (`str`), a sequence of names, or `None` (the
  default). Names are parameter **names** as used in `ctx.params` (for
  `@click.option("--json", "as_json")` the name is `as_json`), not option strings.
* It is stored on the option as the attribute `conflicts_with`, always a `tuple` of
  names: `()` by default, `("b",)` for `"b"`, `("b", "c")` for `["b", "c"]`.
* A name may refer to any parameter (option or argument) **of the same command**.

## Checking

When a command parses its arguments (after all of its parameters have been
processed, before the callback runs), Click checks the conflicts:

1. Parameters are visited in the order the command lists them
   (`Command.get_params`), and for each, the names in its `conflicts_with`, in order.
2. A name that is not the name of a parameter of that command is a programming
   error: raise `TypeError` with exactly
   `Parameter '<name of the declaring parameter>' conflicts with unknown parameter '<name>'.`
   This happens every time the command parses arguments, whatever was given.
3. A parameter counts as **given** only if its value came from the command line or
   from an environment variable (`ctx.get_parameter_source(name)` is
   `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`). Values from
   defaults or `default_map` do not count. An explicitly given flag counts even if its
   value is false (for example `--no-color`).
4. The first pair (declaring parameter, named parameter) where **both** are given
   raises `click.UsageError` (exit code 2 in standalone mode; raised to the caller
   when `standalone_mode=False`; the callback does not run) with exactly:

   `{param} cannot be used with {other}.`

   where each is that parameter's `get_error_hint(ctx)`, the same text Click already
   uses in its other error messages: for example
   `'--json' cannot be used with '--csv'.`; a boolean flag `--color/--no-color` shows
   as `'--color'`; an optional argument `path` shows as `'[PATH]'`.

   A conflict declared on only one side applies whichever order the options are typed
   in; the declaring parameter is always named first.
5. With `ctx.resilient_parsing` (used by shell completion), conflicts are not
   reported (unknown names are still a `TypeError`).

## Help

An option with a non-empty `conflicts_with` adds an item to the bracketed extra
section of its help line, after all existing items (such as `required`):

`conflicts with: <names>`

`<names>` lists, in order and joined with `", "`, each named parameter as its first
option string if it is an option (`opts[0]`, for example `-c` for `-c/--csv`), or its
`human_readable_name` if it is an argument (for example `PATH`); an unknown name is
shown as written. Examples: `JSON.  [conflicts with: -c, PATH]`,
`[required; conflicts with: --b]`. The options that are named do not show anything
extra. To support this, `click.types.OptionHelpExtra` gains an optional key
`conflicts: tuple[str, ...]`, which `Option.get_help_extra` sets.

## Notes

* Do not modify existing tests. You may add your own.
* Keep all existing behaviour and tests passing.
