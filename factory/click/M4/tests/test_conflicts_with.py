import pytest

import click
from click.testing import CliRunner


def make_cli(**json_attrs):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, **json_attrs)
    @click.option("--csv", "as_csv", is_flag=True)
    @click.option("--out", envvar="OUT")
    def cli(as_json, as_csv, out):
        click.echo(f"json={as_json} csv={as_csv} out={out}")

    return cli


def invoke(cli, args, **kw):
    return CliRunner().invoke(cli, args, **kw)


# R1: conflicting parameters given together are a usage error


def test_r1_both_given_is_a_usage_error():
    result = invoke(make_cli(conflicts_with="as_csv"), ["--json", "--csv"])
    assert result.exit_code == 2
    assert "Error: '--json' cannot be used with '--csv'." in result.output
    assert "json=" not in result.output


def test_r1_order_on_the_command_line_does_not_matter():
    result = invoke(make_cli(conflicts_with="as_csv"), ["--csv", "--json"])
    assert result.exit_code == 2
    assert "'--json' cannot be used with '--csv'." in result.output


def test_r1_declared_on_one_side_only():
    @click.command()
    @click.option("--a", is_flag=True)
    @click.option("--b", is_flag=True, conflicts_with=["a"])
    def cli(a, b):
        click.echo("ran")

    result = invoke(cli, ["--a", "--b"])
    assert result.exit_code == 2
    assert "'--b' cannot be used with '--a'." in result.output


def test_r1_sequence_of_names():
    cli = make_cli(conflicts_with=["as_csv", "out"])
    result = invoke(cli, ["--json", "--out", "x"])
    assert result.exit_code == 2
    assert "'--json' cannot be used with '--out'." in result.output


def test_r1_argument_as_target():
    @click.command()
    @click.option("--stdin", is_flag=True, conflicts_with="path")
    @click.argument("path", required=False)
    def cli(stdin, path):
        click.echo("ran")

    result = invoke(cli, ["--stdin", "file.txt"])
    assert result.exit_code == 2
    assert "'--stdin' cannot be used with '[PATH]'." in result.output


def test_r1_raises_without_standalone_mode():
    with pytest.raises(click.UsageError, match="'--json' cannot be used with '--csv'."):
        make_cli(conflicts_with="as_csv").main(["--json", "--csv"], standalone_mode=False)


# R2: only values from the command line or the environment count


def test_r2_one_side_alone_is_fine():
    cli = make_cli(conflicts_with="as_csv")
    result = invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert "json=True csv=False" in result.output


def test_r2_environment_counts():
    cli = make_cli(conflicts_with="out")
    result = invoke(cli, ["--json"], env={"OUT": "x"})
    assert result.exit_code == 2
    assert "'--json' cannot be used with '--out'." in result.output


def test_r2_defaults_do_not_count():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with="out")
    @click.option("--out", default="report.txt")
    def cli(as_json, out):
        click.echo(f"json={as_json} out={out}")

    result = invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert "json=True out=report.txt" in result.output


def test_r2_default_map_does_not_count():
    cli = make_cli(conflicts_with="out")
    result = invoke(cli, ["--json"], default_map={"out": "x"})
    assert result.exit_code == 0, result.output
    assert "json=True" in result.output


def test_r2_explicit_flag_counts_even_if_false():
    @click.command()
    @click.option("--color/--no-color", default=False, conflicts_with="plain")
    @click.option("--plain", is_flag=True)
    def cli(color, plain):
        click.echo("ran")

    result = invoke(cli, ["--no-color", "--plain"])
    assert result.exit_code == 2
    assert "'--color' cannot be used with '--plain'." in result.output


# R3: declaration order, unknown names, completion


def test_r3_first_conflict_in_declaration_order():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["c", "b"])
    @click.option("--b", is_flag=True, conflicts_with="c")
    @click.option("--c", is_flag=True)
    def cli(a, b, c):
        pass

    result = invoke(cli, ["--c", "--b", "--a"])
    assert "'--a' cannot be used with '--c'." in result.output
    result = invoke(cli, ["--c", "--b"])
    assert "'--b' cannot be used with '--c'." in result.output


def test_r3_unknown_name_is_a_type_error():
    cli = make_cli(conflicts_with="as_cvs")
    result = invoke(cli, [])
    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == "Parameter 'as_json' conflicts with unknown parameter 'as_cvs'."


def test_r3_scoped_to_one_command():
    @click.group()
    @click.option("--verbose", is_flag=True)
    def grp(verbose):
        pass

    @grp.command()
    @click.option("--quiet", is_flag=True, conflicts_with="verbose")
    def sub(quiet):
        click.echo("ran")

    result = invoke(grp, ["--verbose", "sub", "--quiet"])
    assert isinstance(result.exception, TypeError)
    assert "conflicts with unknown parameter 'verbose'" in str(result.exception)


def test_r3_resilient_parsing_does_not_fail():
    cli = make_cli(conflicts_with="as_csv")
    ctx = cli.make_context("cli", ["--json", "--csv"], resilient_parsing=True)
    assert ctx.params["as_json"] is True
    assert ctx.params["as_csv"] is True


# R4: attribute and help


def test_r4_attribute_is_a_tuple():
    assert click.Option(["--a"]).conflicts_with == ()
    assert click.Option(["--a"], conflicts_with="b").conflicts_with == ("b",)
    assert click.Option(["--a"], conflicts_with=["b", "c"]).conflicts_with == ("b", "c")


def test_r4_help_lists_conflicts():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, help="JSON.", conflicts_with=["as_csv", "path"])
    @click.option("-c", "--csv", "as_csv", is_flag=True)
    @click.argument("path", required=False)
    def cli(as_json, as_csv, path):
        pass

    result = invoke(cli, ["--help"])
    assert "JSON.  [conflicts with: -c, PATH]" in result.output
    csv_line = next(line for line in result.output.splitlines() if "--csv" in line)
    assert "conflicts" not in csv_line


def test_r4_help_extra_after_required():
    @click.command()
    @click.option("--a", required=True, conflicts_with="b")
    @click.option("--b")
    def cli(a, b):
        pass

    result = invoke(cli, ["--help"])
    assert "[required; conflicts with: --b]" in result.output


def test_r4_help_shows_unknown_name_as_written():
    cli = make_cli(conflicts_with=["as_cvs", "as_csv"])
    result = invoke(cli, ["--help"])
    assert result.exit_code == 0, result.output
    assert "[conflicts with: as_cvs, --csv]" in result.output
