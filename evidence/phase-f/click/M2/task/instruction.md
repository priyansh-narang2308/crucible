# Add a `Duration` parameter type to Click

The repository at `/app` is Click (Python). Add a new parameter type, `click.Duration`,
that converts human-friendly durations such as `90s`, `1h30m` or `250ms` into
`datetime.timedelta` objects. It is defined in `click/types.py` and exported from the
top-level `click` package.

## Constructor

`click.Duration(min: timedelta | None = None, max: timedelta | None = None)`

* `min` and `max` are optional, **inclusive** bounds.
* If both are given and `min > max`, raise `ValueError` with the message
  `'min' must not be greater than 'max'.`

## Accepted input

* A `datetime.timedelta` is accepted as is (the same object is returned), but it is still
  checked against the bounds.
* A string is first stripped of leading and trailing whitespace. What remains must be one
  or more parts, each part being one or more ASCII digits `0-9` followed directly by a
  unit. The units, in this exact order, are `d` (days), `h` (hours), `m` (minutes), `s`
  (seconds) and `ms` (milliseconds). Each unit may appear at most once, and parts must
  appear in that order (largest unit first). Units are lowercase. Leading zeros are fine
  (`007m`). Examples: `90s`, `1h30m`, `2d`, `250ms`, `1d2h3m4s5ms`, `0s`.
* The result is the `timedelta` sum of the parts.

## Rejected input

Everything else fails (via `self.fail(...)`, so it becomes a `click.BadParameter` /
usage error) with exactly the message `{value!r} is not a valid duration.`, where
`value` is the original value given to `convert` (for example `'10 minutes' is not a
valid duration.` or `5 is not a valid duration.` for the integer 5). That includes:
empty or blank strings, a number without a unit, a unit without a number, wrong order
or repeated units, uppercase units, signs, fractions, internal whitespace, unknown
units, non-ASCII digits, non-string values, and values too large for `timedelta`.

## Bounds

After conversion (and for `timedelta` inputs):

* below `min`: `Duration {value} is less than the minimum {min}.`
* above `max`: `Duration {value} is more than the maximum {max}.`

where each placeholder is `str()` of the `timedelta` (for example
`Duration 0:00:09.999000 is less than the minimum 0:00:10.`).

## Integration

* `name` is `"duration"`, so the default help metavar is `DURATION`.
* `repr(click.Duration())` is `"Duration"`.
* `to_info_dict()` returns the usual `param_type` (`"Duration"`) and `name` keys plus
  `min` and `max` (the `timedelta` bounds or `None`).
* It works like any other type for defaults, environment variables and `multiple=True`.

Do not modify existing tests. Keep all existing behaviour and tests passing.
