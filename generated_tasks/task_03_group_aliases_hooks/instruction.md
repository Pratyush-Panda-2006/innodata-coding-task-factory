# Feature: Group Subcommand Aliasing & Lifecycle Hooks

## Overview
Extend `click.Group` with first-class subcommand aliasing and `before_command` / `after_command` lifecycle hooks.

## Requirements
1. **Subcommand Aliasing**:
   - `Group.add_command(cmd, name=None, aliases=None)` accepts an optional `aliases: cabc.Sequence[str] | None = None`.
   - `@group.command(..., aliases=[...])` and `@group.group(..., aliases=[...])` forward `aliases` to `add_command`.
   - `Group.get_command(ctx, cmd_name)` resolves registered aliases to the canonical `Command` object.
   - `Group.format_commands(ctx, formatter)` displays aliases alongside the canonical command name, e.g. `deploy (d, dep)`.
   - `Group.list_commands(ctx)` continues to return only canonical command names (no duplicate entries for aliases).
2. **Lifecycle Hooks**:
   - Add `@group.before_command` decorator (registers a callable `fn(ctx)` invoked right before the resolved subcommand's `invoke(sub_ctx)` runs).
   - Add `@group.after_command` decorator (registers a callable `fn(ctx, result)` invoked right after the resolved subcommand's `invoke(sub_ctx)` returns, receiving the subcommand `Context` and return value).
   - Multiple `before_command` and `after_command` hooks execute in registration order.
   - Hooks work for standard single-subcommand group invocations (`not self.chain`).
