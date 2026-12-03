# Coding Task Factory — Validation Evidence Report

- **Run ID**: `8ef6f03017`
- **Target Repo**: `https://github.com/pallets/click`
- **Base Tag / Commit**: `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
- **LLM Provider**: `builtin`
- **Baseline Regression Suite**: 2459 passed
- **Started**: 2026-12-03T04:58:15.542794+00:00
- **Finished**: 2026-12-03T04:58:59.184849+00:00

## Harbor `nop` vs `oracle` Validation Matrix

| Task ID | Category | `nop` Reward | `oracle` Reward | Regression (pass_to_pass) | Feature (fail_to_pass) | Mutation Check | Mode | Latency | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |
| `task_01_option_exclusivity` | Option / Parameter Validation & Mutual Exclusivity | `0.0` | `1.0` | 12/12 | 5/5 | PASS | `local-verifier` | 5.55s | **PASSED** |
| `task_02_duration_param_type` | ParamType Subclass & Type-Coercion Pipeline | `0.0` | `1.0` | 12/12 | 5/5 | PASS | `local-verifier` | 5.24s | **PASSED** |
| `task_03_group_aliases_hooks` | Command Group Routing, Aliasing & Lifecycle Hooks | `0.0` | `1.0` | 12/12 | 4/4 | PASS | `local-verifier` | 5.69s | **PASSED** |
| `task_04_context_state_env` | Context State Propagation & Env/Config Resolution | `0.0` | `1.0` | 12/12 | 3/3 | PASS | `local-verifier` | 5.33s | **PASSED** |
| `task_05_structured_help_export` | Help Formatter & Structured CLI Output | `0.0` | `1.0` | 12/12 | 3/3 | PASS | `local-verifier` | 5.27s | **PASSED** |

## Mutation Testing Details

- **task_01_option_exclusivity** (`src/click/core.py:1396`): Forced `if not ctx.resilient_parsing:` condition to `False` -> 2/5 feature tests failed under mutation
- **task_02_duration_param_type** (`src/click/types.py:1471`): Replaced `return info` with `return None` -> 1/5 feature tests failed under mutation
- **task_03_group_aliases_hooks** (`src/click/core.py:1821`): Forced `if aliases:` condition to `False` -> 4/4 feature tests failed under mutation
- **task_04_context_state_env** (`src/click/core.py:543`): Forced `if key in cur._state:` condition to `False` -> 1/3 feature tests failed under mutation
- **task_05_structured_help_export** (`src/click/core.py:1262`): Forced `if self.help is not None:` condition to `False` -> 1/3 feature tests failed under mutation
