import pytest

import click
from click.testing import CliRunner

SECRET = "s3cr3t-T0KEN"
HIDDEN = "the value is hidden because this option is sensitive."


def invoke(cli, args, **kw):
    return CliRunner().invoke(cli, args, **kw)


# R1: errors never echo a sensitive value


def test_r1_conversion_error_is_redacted():
    @click.command()
    @click.option("--pin", type=int, sensitive=True)
    def cli(pin):
        pass

    result = invoke(cli, ["--pin", SECRET])
    assert result.exit_code == 2
    assert f"Error: Invalid value for '--pin': {HIDDEN}" in result.output
    assert SECRET not in result.output


def test_r1_callback_error_is_redacted():
    def check(ctx, param, value):
        raise click.BadParameter(f"{value!r} is not a known token")

    @click.command()
    @click.option("--token", sensitive=True, callback=check)
    def cli(token):
        pass

    result = invoke(cli, ["--token", SECRET])
    assert result.exit_code == 2
    assert HIDDEN in result.output
    assert SECRET not in result.output


def test_r1_environment_and_multiple_values():
    @click.command()
    @click.option("--key", type=int, multiple=True, sensitive=True, envvar="KEYS")
    def cli(key):
        pass

    result = invoke(cli, ["--key", "1", "--key", SECRET])
    assert HIDDEN in result.output
    assert SECRET not in result.output
    result = invoke(cli, [], env={"KEYS": SECRET})
    assert HIDDEN in result.output
    assert SECRET not in result.output


def test_r1_exception_is_not_chained():
    @click.command()
    @click.option("--pin", type=click.IntRange(0, 9), sensitive=True)
    def cli(pin):
        pass

    with pytest.raises(click.BadParameter) as e:
        cli.main(["--pin", "12345"], standalone_mode=False)
    assert e.value.message == HIDDEN
    assert e.value.__cause__ is None
    assert e.value.__suppress_context__ is True
    assert "12345" not in e.value.format_message()


def test_r1_valid_value_and_missing_value_unchanged():
    @click.command()
    @click.option("--token", required=True, sensitive=True)
    def cli(token):
        click.echo(f"len={len(token)}")

    result = invoke(cli, ["--token", SECRET])
    assert result.exit_code == 0, result.output
    assert f"len={len(SECRET)}" in result.output
    result = invoke(cli, [])
    assert result.exit_code == 2
    assert "Missing option '--token'." in result.output


def test_r1_attribute_and_non_sensitive_unchanged():
    assert click.Option(["--a"]).sensitive is False
    assert click.Option(["--a"], sensitive=True).sensitive is True

    @click.command()
    @click.option("--pin", type=int)
    def cli(pin):
        pass

    result = invoke(cli, ["--pin", "abc"])
    assert "'abc' is not a valid integer." in result.output


# R2: help never shows a sensitive default


def test_r2_show_default_hides_value():
    @click.command()
    @click.option("--token", default=SECRET, show_default=True, sensitive=True, help="API token.")
    @click.option("--region", default="eu", show_default=True)
    def cli(token, region):
        pass

    result = invoke(cli, ["--help"])
    assert SECRET not in result.output
    assert "[default: eu]" in result.output


def test_r2_context_show_default_hides_value():
    @click.command(context_settings={"show_default": True})
    @click.option("--token", default=SECRET, sensitive=True, envvar="TOKEN", show_envvar=True)
    def cli(token):
        pass

    result = invoke(cli, ["--help"])
    assert SECRET not in result.output
    assert "[env var: TOKEN]" in result.output


def test_r2_string_show_default_is_still_shown():
    @click.command()
    @click.option("--token", default=SECRET, show_default="from vault", sensitive=True)
    def cli(token):
        pass

    result = invoke(cli, ["--help"])
    assert "[default: (from vault)]" in result.output
    assert SECRET not in result.output


# R3: the info dict hides a sensitive default


def test_r3_info_dict_hides_default():
    info = click.Option(["--token"], default=SECRET, sensitive=True).to_info_dict()
    assert info["default"] == "<hidden>"
    assert info["sensitive"] is True
    assert SECRET not in repr(info)


def test_r3_info_dict_without_default_or_not_sensitive():
    info = click.Option(["--token"], sensitive=True).to_info_dict()
    assert info["default"] is None
    assert info["sensitive"] is True
    plain = click.Option(["--region"], default="eu").to_info_dict()
    assert plain["default"] == "eu"
    assert "sensitive" not in plain


def test_r3_command_info_dict():
    @click.command()
    @click.option("--token", default=SECRET, sensitive=True)
    def cli(token):
        pass

    info = cli.to_info_dict(click.Context(cli))
    assert SECRET not in repr(info)


# R4: prompts


def test_r4_prompt_hides_input_by_default():
    assert click.Option(["--token"], sensitive=True).hide_input is True
    assert click.Option(["--token"], sensitive=True, hide_input=False).hide_input is False
    assert click.Option(["--token"]).hide_input is False

    seen = []

    @click.command()
    @click.option("--token", prompt=True, sensitive=True)
    def cli(token):
        seen.append(token)

    result = invoke(cli, [], input=SECRET + "\n")
    assert result.exit_code == 0, result.output
    assert seen == [SECRET]
    assert SECRET not in result.output


def test_r4_prompt_does_not_show_default():
    @click.command()
    @click.option("--token", prompt=True, default=SECRET, show_default=True, sensitive=True)
    def cli(token):
        click.echo(f"same={token == SECRET}")

    result = invoke(cli, [], input="\n")
    assert result.exit_code == 0, result.output
    assert "same=True" in result.output
    assert SECRET not in result.output


def test_r4_visible_prompt_error_is_redacted():
    @click.command()
    @click.option("--pin", prompt=True, type=int, sensitive=True, hide_input=False)
    def cli(pin):
        click.echo(f"pin={pin}")

    result = invoke(cli, [], input="bad-" + SECRET + "\n7\n")
    assert result.exit_code == 0, result.output
    assert f"Error: {HIDDEN}" in result.output
    assert "pin=7" in result.output
    assert result.output.count(SECRET) == 1  # only the typed (visible) input itself
