import pytest
import click
from click.testing import CliRunner


def test_context_state_inheritance_and_isolation():
    @click.group()
    @click.pass_context
    def cli(ctx):
        ctx.set_state("tenant", "acme")
        ctx.set_state("retries", 3)

    @cli.command()
    @click.pass_context
    def child(ctx):
        # Override in child should not mutate parent
        ctx.set_state("retries", 5)
        assert ctx.get_state("tenant") == "acme"
        assert ctx.get_state("retries") == 5
        assert ctx.parent.get_state("retries") == 3
        assert ctx.get_state("tenant", inherit=False) is None
        click.echo(f"{ctx.get_state('tenant')}:{ctx.get_state('retries')}")

    runner = CliRunner()
    res = runner.invoke(cli, ["child"])
    assert res.exit_code == 0
    assert res.output.strip() == "acme:5"


def test_context_require_state_checks_missing_and_type():
    @click.command()
    def cmd():
        pass

    with click.Context(cmd) as ctx:
        with pytest.raises(LookupError):
            ctx.require_state("db_url")

        ctx.set_state("port", "not-an-int")
        with pytest.raises(TypeError):
            ctx.require_state("port", expected_type=int)

        ctx.set_state("port", 5432)
        assert ctx.require_state("port", expected_type=int) == 5432


def test_context_resolve_envvar_hierarchy():
    @click.group()
    def root():
        pass

    @root.command()
    def sub():
        pass

    env = {
        "MYAPP_API_KEY": "root-key",
        "MYAPP_SUB_TIMEOUT": "15",
    }
    with click.Context(root, info_name="root", auto_envvar_prefix="MYAPP") as parent_ctx:
        with click.Context(sub, info_name="sub", parent=parent_ctx, auto_envvar_prefix="MYAPP_SUB") as child_ctx:
            assert child_ctx.resolve_envvar("timeout", environ=env) == "15"
            assert child_ctx.resolve_envvar("api-key", environ=env) == "root-key"
            assert child_ctx.resolve_envvar("missing", default="fallback", environ=env) == "fallback"
