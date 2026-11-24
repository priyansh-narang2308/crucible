import enum

import pytest

import click
from click.testing import CliRunner

ACTIONS = ["build", "deploy", "destroy"]


def run(choice, args, **opt):
    @click.command()
    @click.option("--action", type=choice, **opt)
    def cli(action):
        click.echo(f"action={action!r}")

    return CliRunner().invoke(cli, args)


def message(choice, value):
    with pytest.raises(click.BadParameter) as e:
        choice.convert(value, None, None)
    return e.value.message


class Color(enum.Enum):
    RED = 1
    GREEN = 2


# R1: a unique prefix resolves to the original choice


def test_r1_unique_prefix_on_the_command_line():
    choice = click.Choice(ACTIONS, allow_prefix=True)
    result = run(choice, ["--action", "b"])
    assert result.exit_code == 0, result.output
    assert "action='build'" in result.output
    result = run(choice, ["--action", "dep"])
    assert result.exit_code == 0, result.output
    assert "action='deploy'" in result.output


def test_r1_enum_prefix_returns_the_member():
    choice = click.Choice(Color, case_sensitive=False, allow_prefix=True)
    assert choice.convert("gr", None, None) is Color.GREEN


def test_r1_case_insensitive_prefix():
    choice = click.Choice(["Alpha", "Beta"], case_sensitive=False, allow_prefix=True)
    assert choice.convert("AL", None, None) == "Alpha"


def test_r1_case_sensitive_prefix_must_match_case():
    choice = click.Choice(["Alpha", "Beta"], allow_prefix=True)
    assert choice.convert("Al", None, None) == "Alpha"
    assert message(choice, "al") == "'al' is not one of 'Alpha', 'Beta'."


def test_r1_token_normalize_func_applies():
    @click.command(context_settings={"token_normalize_func": str.lower})
    @click.option("--level", type=click.Choice(["Debug", "Info"], allow_prefix=True))
    def cli(level):
        click.echo(f"level={level!r}")

    result = CliRunner().invoke(cli, ["--level", "DE"])
    assert result.exit_code == 0, result.output
    assert "level='Debug'" in result.output


def test_r1_non_string_choices():
    choice = click.Choice([100, 250], allow_prefix=True)
    assert choice.convert("2", None, None) == 250


def test_r1_default_and_envvar():
    choice = click.Choice(ACTIONS, allow_prefix=True)
    result = run(choice, [], default="des")
    assert "action='destroy'" in result.output

    @click.command()
    @click.option("--action", type=choice, envvar="ACTION")
    def cli(action):
        click.echo(f"action={action!r}")

    result = CliRunner().invoke(cli, [], env={"ACTION": "bu"})
    assert "action='build'" in result.output


# R2: an exact match always wins over a prefix match


def test_r2_exact_match_beats_a_longer_choice():
    choice = click.Choice(["test", "testing"], allow_prefix=True)
    assert choice.convert("test", None, None) == "test"
    assert choice.convert("testi", None, None) == "testing"


def test_r2_exact_match_after_normalization():
    choice = click.Choice(["ab", "ABC"], case_sensitive=False, allow_prefix=True)
    assert choice.convert("AB", None, None) == "ab"
    assert choice.convert("aBc", None, None) == "ABC"


# R3: ambiguous and empty prefixes


def test_r3_ambiguous_prefix_message():
    choice = click.Choice(["start", "stop", "status"], allow_prefix=True)
    assert message(choice, "st") == "'st' is ambiguous; it could be 'start', 'stop', 'status'."


def test_r3_ambiguous_lists_normalized_values_in_choice_order():
    choice = click.Choice(["Stop", "Start", "Run"], case_sensitive=False, allow_prefix=True)
    assert message(choice, "S") == "'S' is ambiguous; it could be 'stop', 'start'."


def test_r3_ambiguous_on_the_command_line():
    choice = click.Choice(["start", "stop", "status"], allow_prefix=True)
    result = run(choice, ["--action", "sta"])
    assert result.exit_code == 2
    assert (
        "Invalid value for '--action': 'sta' is ambiguous; it could be 'start', 'status'."
        in result.output
    )


def test_r3_empty_value_never_prefix_matches():
    assert message(click.Choice(["only"], allow_prefix=True), "") == "'' is not 'only'."


def test_r3_no_match_keeps_the_existing_message():
    choice = click.Choice(ACTIONS, allow_prefix=True)
    assert message(choice, "x") == "'x' is not one of 'build', 'deploy', 'destroy'."
    assert message(choice, "buildx") == "'buildx' is not one of 'build', 'deploy', 'destroy'."


# R4: off by default; introspection, help and completion


def test_r4_off_by_default():
    choice = click.Choice(ACTIONS)
    assert choice.allow_prefix is False
    assert message(choice, "b") == "'b' is not one of 'build', 'deploy', 'destroy'."


def test_r4_attribute_is_stored():
    assert click.Choice(ACTIONS, allow_prefix=True).allow_prefix is True


def test_r4_info_dict():
    assert click.Choice(["a"], allow_prefix=True).to_info_dict() == {
        "param_type": "Choice",
        "name": "choice",
        "choices": ("a",),
        "case_sensitive": True,
        "allow_prefix": True,
    }
    assert "allow_prefix" not in click.Choice(["a"], allow_prefix=False).to_info_dict()


def test_r4_help_and_completion_unchanged():
    choice = click.Choice(ACTIONS, allow_prefix=True)

    @click.command()
    @click.option("--action", type=choice)
    def cli(action):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert "[build|deploy|destroy]" in result.output
    ctx = click.Context(cli)
    param = cli.params[0]
    assert [c.value for c in choice.shell_complete(ctx, param, "de")] == ["deploy", "destroy"]
