from datetime import timedelta
import click
from click.testing import CliRunner


def test_duration_single_and_compound_units():
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cli(timeout):
        click.echo(f"{int(timeout.total_seconds())}")

    runner = CliRunner()
    assert runner.invoke(cli, ["--timeout", "30s"]).output.strip() == "30"
    assert runner.invoke(cli, ["--timeout", "1h30m15s"]).output.strip() == "5415"
    assert runner.invoke(cli, ["--timeout", "2d"]).output.strip() == "172800"


def test_duration_milliseconds_and_float_seconds():
    dtype = click.DurationParamType(as_timedelta=False)
    assert dtype.convert("500ms", None, None) == 0.5
    assert dtype.convert("1.5m", None, None) == 90.0
    assert dtype.convert("12.5", None, None) == 12.5


def test_duration_bounds_validation():
    @click.command()
    @click.option(
        "--wait",
        type=click.DurationParamType(min=timedelta(seconds=5), max=timedelta(minutes=2)),
    )
    def cli(wait):
        click.echo(str(wait.total_seconds()))

    runner = CliRunner()
    assert runner.invoke(cli, ["--wait", "10s"]).exit_code == 0
    assert runner.invoke(cli, ["--wait", "2s"]).exit_code == 2
    assert runner.invoke(cli, ["--wait", "5m"]).exit_code == 2


def test_duration_rejects_negative_and_invalid_units():
    @click.command()
    @click.option("--ttl", type=click.DURATION)
    def cli(ttl):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--ttl", "-5s"]).exit_code == 2
    assert runner.invoke(cli, ["--ttl", "10x"]).exit_code == 2
    assert runner.invoke(cli, ["--ttl", ""]).exit_code == 2


def test_duration_allow_negative_and_info_dict():
    dtype = click.DurationParamType(as_timedelta=True, allow_negative=True, min=-10, max=60)
    assert dtype.convert("-5s", None, None) == timedelta(seconds=-5)
    info = dtype.to_info_dict()
    assert info["name"] == "duration"
    assert info["allow_negative"] is True
    assert info["min"] == -10.0
    assert info["max"] == 60.0
