# Add sensitive options to Click

The repository at `/app` is Click (Python). Add `sensitive=True` for options that hold
secrets (tokens, passwords, keys). Click must then never show the option's value in
its own output. Options that are not sensitive behave exactly as before.

## API

* `click.Option` (and `@click.option`) accepts a new keyword argument
  `sensitive: bool` (default `False`), stored as the attribute `sensitive`.
* The default of `hide_input` changes from `False` to "same as `sensitive`": a
  sensitive option has `hide_input == True` unless `hide_input` is passed explicitly
  (an explicit `hide_input=False` is respected). Non-sensitive options still default
  to `hide_input == False`.

## 1. Errors never echo the value

If processing a sensitive option's value raises `click.BadParameter` (type conversion,
range checks, or a callback raising `BadParameter`), from any source (command line,
environment variable, default, prompt, `multiple`), it is replaced by a new
`BadParameter` for the same option and context whose message is exactly:

`the value is hidden because this option is sensitive.`

so the command line shows
`Error: Invalid value for '--pin': the value is hidden because this option is sensitive.`
The new exception must not chain the original one (raise it `from None`, so
`__cause__` is `None` and `__suppress_context__` is `True`).

`click.MissingParameter` (a required option that is missing) is **not** replaced; it
keeps its normal message. Valid values are passed to the callback unchanged.

## 2. Help never shows the default

For a sensitive option, `show_default=True` (on the option or through the context's
`show_default`) does not print the default value in `--help`. A `show_default` that
is a string is author-written text, not the value, and is still shown as today
(`[default: (from vault)]`). Other help items (such as the env var) are unchanged.

## 3. The info dict hides the default

`Option.to_info_dict()` for a sensitive option:

* reports `"default": "<hidden>"` when the default would otherwise be reported as a
  value other than `None`, and keeps `None` when it would be `None`;
* has the extra key `"sensitive": True`.

For a non-sensitive option the info dict is exactly as before (no `sensitive` key).
This also applies to the parameters inside `Command.to_info_dict()`.

## 4. Prompts

* A prompt for a sensitive option hides input by default (see `hide_input` above).
* It never shows the default value in the prompt text, even with
  `show_default=True` (a string `show_default` is still shown). Pressing Enter still
  accepts the default.
* If a prompted value is invalid, the error shown is the redacted message above,
  for example `Error: the value is hidden because this option is sensitive.`

## Notes

* Do not modify existing tests. You may add your own.
* Keep all existing behaviour and tests passing.
