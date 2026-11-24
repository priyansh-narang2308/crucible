# Add response-file support to Click

The repository at `/app` is Click (Python). Add support for **response files**: an
argument such as `@args.txt` is replaced by the arguments listed in that file, before
the command line is parsed. This is a new, opt-in feature; nothing changes for
applications that do not enable it.

## Enabling it

* `click.Context` accepts a new keyword argument `response_file_prefix: str | None`
  (default `None`). It is stored on the context as the attribute
  `response_file_prefix`. A child context that does not set it inherits the parent's
  value. Like other context settings, it can be given through
  `context_settings={"response_file_prefix": "@"}` on a command or group.
* Expansion is performed once, on the arguments of the **top-level** command (the
  command whose `main()` is called; `CliRunner.invoke` goes through `main()`), using
  the top-level context's `response_file_prefix`. A prefix set only on a subcommand
  does not cause any expansion.
* When the prefix is `None` (or an empty string), arguments are not changed at all.

## Expansion rules

With prefix `P` (for example `@`), arguments are processed from left to right:

1. An argument equal to `P` alone is kept as is.
2. An argument that starts with `P` twice (`PP...`) is an escape: one `P` is removed and
   the rest is kept as a literal argument; no file is read. For example, `@@name`
   becomes `@name`, and `@@` becomes `@`.
3. Any other argument that starts with `P` names a file: `@args.txt` reads the file
   `args.txt` (a path relative to the current working directory, or absolute). The
   argument is replaced, in place, by the file's lines:
   * the file is read as UTF-8 and split on `\n` only; a single trailing `\r` is
     removed from each line, so `\r\n` files work; no other line-ending translation is
     done (a `\r` elsewhere in a line is part of the argument);
   * each non-empty line is exactly one argument; empty lines are skipped; all other
     whitespace, including leading and trailing spaces, is kept;
   * lines are themselves processed with these same rules, so response files can
     include other response files, and the escape works inside files.
4. Once an argument exactly equal to `--` has been produced (typed on the command line
   or coming from a response file), it is kept, and **no later argument** is expanded or
   un-escaped; everything after it is kept exactly as is.

Reading the same file more than once is fine (for example, listing it twice). A file
must not include itself, directly or through other files; files are compared by their
resolved real path.

## Errors

Errors are reported as `click.UsageError` (exit code 2 in standalone mode; raised to the
caller when `standalone_mode=False`), and the command callback does not run:

* a file that includes itself: the message is exactly
  `Response file '<name>' includes itself.` where `<name>` is the path as written in the
  argument that would re-open it (without the prefix);
* a file that cannot be read (missing, a directory, not valid UTF-8, ...): the message
  starts with `Could not read response file '<name>'` (again the path as written),
  followed by `: ` and the reason.

## Notes

* Do not modify existing tests. You may add your own.
* Keep all existing behaviour and tests passing.
