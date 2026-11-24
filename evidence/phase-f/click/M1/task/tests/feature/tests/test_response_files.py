import os

import pytest

import click
from click.testing import CliRunner


def make_cli(prefix="@"):
    settings = {} if prefix is None else {"response_file_prefix": prefix}

    @click.command(context_settings=settings)
    @click.option("--name", default="anon")
    @click.option("--flag", is_flag=True)
    @click.argument("rest", nargs=-1)
    def cli(name, flag, rest):
        click.echo(f"name={name}")
        click.echo(f"flag={flag}")
        click.echo(f"rest={list(rest)!r}")

    return cli


def write(name, text, newline=None):
    with open(name, "w", encoding="utf-8", newline=newline) as f:
        f.write(text)


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return CliRunner()


# R1: expansion in place, one argument per line


def test_r1_expands_lines_in_place(runner):
    write("a.txt", "--name\nAlice\nmiddle\n")
    result = runner.invoke(make_cli(), ["first", "@a.txt", "last"])
    assert result.exit_code == 0, result.output
    assert "name=Alice" in result.output
    assert "rest=['first', 'middle', 'last']" in result.output


def test_r1_blank_lines_skipped_and_spaces_kept(runner):
    write("a.txt", "  spaced value  \n\n\nx\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['  spaced value  ', 'x']" in result.output


def test_r1_crlf_line_endings(runner):
    write("a.txt", "--flag\r\none\r\ntwo\r\n", newline="")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "flag=True" in result.output
    assert "rest=['one', 'two']" in result.output


def test_r1_lone_cr_inside_a_line_is_kept(runner):
    write("a.txt", "a\rb\r\nc\n", newline="")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['a\\rb', 'c']" in result.output


def test_r1_utf8_content(runner):
    write("a.txt", "--name\nZoë ☃\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "name=Zoë ☃" in result.output


def test_r1_custom_prefix(runner):
    write("a.txt", "x\n")
    result = runner.invoke(make_cli(prefix="+"), ["+a.txt", "@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['x', '@a.txt']" in result.output


def test_r1_group_reaches_subcommand(runner):
    @click.group(context_settings={"response_file_prefix": "@"})
    def grp():
        pass

    @grp.command()
    @click.option("--count", type=int)
    def sub(count):
        ctx = click.get_current_context()
        click.echo(f"count={count} prefix={ctx.response_file_prefix}")

    write("a.txt", "sub\n--count\n3\n")
    result = runner.invoke(grp, ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "count=3 prefix=@" in result.output


def test_r1_main_with_explicit_args(runner):
    write("a.txt", "--name\nBob\n")
    cli = make_cli()
    with pytest.raises(SystemExit) as e:
        cli.main(["@a.txt"], prog_name="cli")
    assert e.value.code == 0


# R2: off unless configured; a lone prefix is literal


def test_r2_off_by_default(runner):
    write("a.txt", "--name\nAlice\n")
    result = runner.invoke(make_cli(prefix=None), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "name=anon" in result.output
    assert "rest=['@a.txt']" in result.output


def test_r2_context_default_is_none():
    @click.command()
    def cli():
        click.echo(repr(click.get_current_context().response_file_prefix))

    result = CliRunner().invoke(cli, [])
    assert result.output.strip() == "None"


def test_r2_lone_prefix_is_literal(runner):
    result = runner.invoke(make_cli(), ["@", "x"])
    assert result.exit_code == 0, result.output
    assert "rest=['@', 'x']" in result.output


def test_r2_subcommand_setting_alone_does_not_expand(runner):
    @click.group()
    def grp():
        pass

    @grp.command(context_settings={"response_file_prefix": "@"})
    @click.argument("rest", nargs=-1)
    def sub(rest):
        click.echo(f"rest={list(rest)!r}")

    write("a.txt", "x\n")
    result = runner.invoke(grp, ["sub", "@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['@a.txt']" in result.output


# R3: doubled prefix escapes; nothing is expanded after "--"


def test_r3_doubled_prefix_is_literal(runner):
    write("a.txt", "SHOULD-NOT-BE-READ\n")
    result = runner.invoke(make_cli(), ["@@a.txt", "@@"])
    assert result.exit_code == 0, result.output
    assert "rest=['@a.txt', '@']" in result.output


def test_r3_escape_inside_a_file(runner):
    write("a.txt", "@@handle\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['@handle']" in result.output


def test_r3_nothing_expanded_after_double_dash(runner):
    write("a.txt", "SHOULD-NOT-BE-READ\n")
    result = runner.invoke(make_cli(), ["--", "@a.txt", "@@b", "@missing.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['@a.txt', '@@b', '@missing.txt']" in result.output


def test_r3_double_dash_inside_a_file_stops_expansion(runner):
    write("a.txt", "one\n--\n@b.txt\n")
    write("b.txt", "SHOULD-NOT-BE-READ\n")
    result = runner.invoke(make_cli(), ["@a.txt", "@b.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['one', '@b.txt', '@b.txt']" in result.output


# R4: nested files; a file may not include itself


def test_r4_nested_files(runner):
    write("a.txt", "one\n@b.txt\nfour\n")
    write("b.txt", "two\nthree\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['one', 'two', 'three', 'four']" in result.output


def test_r4_same_file_twice_is_allowed(runner):
    write("a.txt", "x\n")
    write("b.txt", "@a.txt\n@a.txt\n")
    result = runner.invoke(make_cli(), ["@b.txt", "@a.txt"])
    assert result.exit_code == 0, result.output
    assert "rest=['x', 'x', 'x']" in result.output


def test_r4_direct_self_inclusion_is_an_error(runner):
    write("a.txt", "x\n@a.txt\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 2
    assert "Response file 'a.txt' includes itself." in result.output
    assert "rest=" not in result.output


def test_r4_indirect_cycle_is_an_error(runner):
    write("a.txt", "@b.txt\n")
    os.mkdir("sub")
    write("b.txt", "@sub/../a.txt\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 2
    assert "Response file 'sub/../a.txt' includes itself." in result.output


# R5: unreadable response files are usage errors


def test_r5_missing_file(runner):
    result = runner.invoke(make_cli(), ["@nope.txt"])
    assert result.exit_code == 2
    assert "Could not read response file 'nope.txt'" in result.output
    assert "rest=" not in result.output


def test_r5_directory_is_not_readable(runner):
    os.mkdir("d")
    result = runner.invoke(make_cli(), ["@d"])
    assert result.exit_code == 2
    assert "Could not read response file 'd'" in result.output


def test_r5_raises_usage_error_without_standalone_mode(runner):
    with pytest.raises(click.UsageError, match="Could not read response file 'nope.txt'"):
        make_cli().main(["@nope.txt"], standalone_mode=False)
