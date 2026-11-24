from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


def run(type_, args, **opt):
    @click.command()
    @click.option("--wait", type=type_, **opt)
    def cli(wait):
        click.echo(f"wait={wait!r}")

    return CliRunner().invoke(cli, args)


# R1: valid durations convert to timedelta


def test_r1_converts():
    cases = {
        "90s": timedelta(seconds=90),
        "1h30m": timedelta(hours=1, minutes=30),
        "2d": timedelta(days=2),
        "250ms": timedelta(milliseconds=250),
        "1d2h3m4s5ms": timedelta(days=1, hours=2, minutes=3, seconds=4, milliseconds=5),
        "0s": timedelta(0),
        "007m": timedelta(minutes=7),
    }
    for text, expected in cases.items():
        assert click.Duration().convert(text, None, None) == expected, text


def test_r1_minutes_and_milliseconds_are_distinct():
    d = click.Duration()
    assert d.convert("1m", None, None) == timedelta(minutes=1)
    assert d.convert("1ms", None, None) == timedelta(milliseconds=1)
    assert d.convert("1m1ms", None, None) == timedelta(minutes=1, milliseconds=1)


def test_r1_surrounding_whitespace_is_ignored():
    assert click.Duration().convert("  5m\t", None, None) == timedelta(minutes=5)


def test_r1_timedelta_passes_through():
    value = timedelta(seconds=3)
    assert click.Duration().convert(value, None, None) is value


def test_r1_on_the_command_line():
    result = run(click.Duration(), ["--wait", "1h"])
    assert result.exit_code == 0, result.output
    assert "wait=datetime.timedelta(seconds=3600)" in result.output


# R2: anything else is rejected with one exact message


def assert_invalid(*texts):
    for text in texts:
        with pytest.raises(click.BadParameter) as e:
            click.Duration().convert(text, None, None)
        assert e.value.message == f"{text!r} is not a valid duration."


def test_r2_empty_or_unitless():
    assert_invalid("", "   ", "5", "ms", "s5")


def test_r2_wrong_order_or_repeated_unit():
    assert_invalid("1m1h", "1s1s", "1s2m")


def test_r2_uppercase_signs_and_fractions():
    assert_invalid("1H", "1S", "-1s", "+1s", "1.5s")


def test_r2_inner_whitespace_and_unknown_unit():
    assert_invalid("1 m", "1m 2s", "1w")


def test_r2_non_ascii_digits():
    assert_invalid("\uff15s")


def test_r2_overflow():
    assert_invalid("99999999999d")


def test_r2_non_string_is_invalid():
    with pytest.raises(click.BadParameter) as e:
        click.Duration().convert(5, None, None)
    assert e.value.message == "5 is not a valid duration."


def test_r2_usage_error_on_the_command_line():
    result = run(click.Duration(), ["--wait", "10 minutes"])
    assert result.exit_code == 2
    assert "Invalid value for '--wait': '10 minutes' is not a valid duration." in result.output


# R3: inclusive bounds


def test_r3_bounds_are_inclusive():
    d = click.Duration(min=timedelta(seconds=10), max=timedelta(minutes=1))
    assert d.convert("10s", None, None) == timedelta(seconds=10)
    assert d.convert("1m", None, None) == timedelta(minutes=1)


def test_r3_below_minimum():
    d = click.Duration(min=timedelta(seconds=10))
    with pytest.raises(click.BadParameter) as e:
        d.convert("9s999ms", None, None)
    assert e.value.message == "Duration 0:00:09.999000 is less than the minimum 0:00:10."


def test_r3_above_maximum():
    d = click.Duration(max=timedelta(hours=1))
    with pytest.raises(click.BadParameter) as e:
        d.convert("1h1ms", None, None)
    assert e.value.message == "Duration 1:00:00.001000 is more than the maximum 1:00:00."


def test_r3_timedelta_values_are_checked_too():
    d = click.Duration(max=timedelta(seconds=1))
    with pytest.raises(click.BadParameter) as e:
        d.convert(timedelta(seconds=2), None, None)
    assert e.value.message == "Duration 0:00:02 is more than the maximum 0:00:01."


def test_r3_min_greater_than_max_is_rejected():
    with pytest.raises(ValueError, match="'min' must not be greater than 'max'."):
        click.Duration(min=timedelta(seconds=2), max=timedelta(seconds=1))


def test_r3_bound_error_on_the_command_line():
    result = run(click.Duration(min=timedelta(seconds=1)), ["--wait", "500ms"])
    assert result.exit_code == 2
    assert "Duration 0:00:00.500000 is less than the minimum 0:00:01." in result.output


# R4: integration with the rest of Click


def test_r4_help_metavar_and_repr():
    @click.command()
    @click.option("--wait", type=click.Duration())
    def cli(wait):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert "--wait DURATION" in result.output
    assert repr(click.Duration()) == "Duration"


def test_r4_info_dict():
    d = click.Duration(min=timedelta(seconds=1))
    assert d.to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
        "min": timedelta(seconds=1),
        "max": None,
    }


def test_r4_default_and_envvar_are_converted():
    result = run(click.Duration(), [], default="2m")
    assert "wait=datetime.timedelta(seconds=120)" in result.output

    @click.command()
    @click.option("--wait", type=click.Duration(), envvar="WAIT")
    def cli(wait):
        click.echo(f"wait={wait!r}")

    result = CliRunner().invoke(cli, [], env={"WAIT": "3s"})
    assert "wait=datetime.timedelta(seconds=3)" in result.output


def test_r4_multiple_values():
    result = run(click.Duration(), ["--wait", "1s", "--wait", "2m"], multiple=True)
    assert result.exit_code == 0, result.output
    assert "datetime.timedelta(seconds=1), datetime.timedelta(seconds=120)" in result.output
