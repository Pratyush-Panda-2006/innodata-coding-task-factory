# Feature: Structured JSON & Markdown Help Export

## Overview
Enable Click commands and groups to export their help metadata as structured JSON or Markdown documentation, plus provide a `@click.help_format_option()` decorator for CLI consumers.

## Requirements
1. **`Command.get_help_data(self, ctx: Context) -> dict[str, t.Any]`**:
   - Returns a JSON-serializable dictionary describing the command:
     - `"name"`: `ctx.info_name or self.name`
     - `"usage"`: `self.get_usage(ctx).strip()`
     - `"help"`: cleaned help text (before ``, or `""` if `None`)
     - `"options"`: list of dicts for non-hidden `Option` parameters (`name`, `opts`, `secondary_opts`, `type`, `required`, `default`, `help`)
     - `"arguments"`: list of dicts for `Argument` parameters (`name`, `type`, `required`, `nargs`, `help`)
     - `"commands"`: (if `isinstance(self, Group)`) list of dicts (`name`, `help`) for non-hidden subcommands
2. **`Command.format_help_json(self, ctx: Context, indent: int = 2) -> str`**:
   - Serializes `self.get_help_data(ctx)` using `json.dumps(..., indent=indent)`.
3. **`Command.format_help_markdown(self, ctx: Context) -> str`**:
   - Renders a clean Markdown document containing:
     - `# <name>` heading
     - Help description paragraph (if present)
     - `## Usage` fenced code block
     - `## Options` table or bullet list (if options exist)
     - `## Arguments` list (if arguments exist)
     - `## Commands` list (if subcommands exist)
4. **`@click.help_format_option(*param_decls, **kwargs)`** in `click.decorators` (exported as `click.help_format_option`):
   - Adds an eager `--help-format` option accepting `Choice(["text", "json", "markdown"], case_sensitive=False)`.
   - When passed on the CLI, prints `ctx.get_help()` (`text`), `ctx.command.format_help_json(ctx)` (`json`), or `ctx.command.format_help_markdown(ctx)` (`markdown`) and exits with `ctx.exit()`.
