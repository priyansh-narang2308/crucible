# Let `click.Choice` accept unique prefixes

The repository at `/app` is Click (Python). Add opt-in **prefix matching** to the
`click.Choice` parameter type, so that `--action dep` can select the choice `deploy`.
Nothing changes for applications that do not enable it.

## API

* `click.Choice` accepts a new keyword argument `allow_prefix: bool` (default `False`),
  after the existing `choices` and `case_sensitive` arguments. It is stored on the
  instance as the attribute `allow_prefix`.

## Matching

Matching works on the **normalized** values that `Choice` already uses: the enum
member name or `str(choice)`, passed through the context's `token_normalize_func` if
any, and casefolded when `case_sensitive=False`. The user's value is normalized the
same way. Then, in this order:

1. **Exact match.** If the normalized value equals a choice's normalized value, that
   choice is returned, exactly as today. An exact match always wins, even if the
   value is also a prefix of other choices (with choices `test` and `testing`, `test`
   selects `test`).
2. **Prefix match** (only when `allow_prefix` is true, and only for a non-empty
   normalized value). Find the choices whose normalized value starts with the
   normalized value:
   * exactly one → return that **original** choice (for example the enum member, or
     the int `250` for `Choice([100, 250])` and the value `"2"`);
   * more than one → fail (`BadParameter`, a usage error with exit code 2 on the
     command line) with exactly this message:

     `{value!r} is ambiguous; it could be {matches}.`

     where `value` is the value as given and `matches` is the `repr` of each matching
     normalized value, joined with `", "`, in the order of the choices. For example:
     `'st' is ambiguous; it could be 'start', 'stop', 'status'.`
   * none → continue to step 3.
3. Otherwise fail with the existing invalid-choice message, unchanged
   (for example `'x' is not one of 'build', 'deploy', 'destroy'.`). An empty value never
   matches as a prefix.

Defaults and environment variables go through the same conversion, so they can also
use prefixes.

## Introspection, help and completion

* `to_info_dict()` gains the key `"allow_prefix": True` **only when** `allow_prefix`
  is true. When it is false, the info dict is exactly as before (no new key).
* Help output (the `[a|b|c]` metavar), shell completion, `repr` and the existing error
  messages are unchanged.

## Notes

* Do not modify existing tests. You may add your own.
* Keep all existing behaviour and tests passing.
