# Technical Explanation — AIDLC Coding Task Factory (Harbor v0.25.x / `pallets/click`)

## 1. Architecture Overview
This project implements the **Innodata AI Hackathon Track 1 (Coding Task Factory)** pipeline using the real open-source Python repository **`pallets/click`** (release `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, located at `repos/click/`) and exporting **Harbor v0.25.x** benchmark task packages under `generated_tasks/<task_id>/`.

Key components:
- **`factory/generator.py` & `generate_tasks.py`**: Generates 5 substantively distinct **new feature-development** tasks directly against `repos/click`, exports Harbor v0.25.x task directories (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`, `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`), and persists task metadata in SQLite (`benchmark.db`).
- **`factory/runner.py`**: Implements a **Zero-Docker Local Validator** (`nop`, `oracle`, and `mutation` checks using `shutil.copytree` + `subprocess` + `pytest`, requiring neither Docker Desktop nor `git.exe`), writes audit logs to `validation_logs/<task_id>/`, computes a deterministic **Task Rigor Score (0–100)**, and executes **Ollama** model benchmarks with a `pass_to_pass` regression guard.
- **`factory/ollama_client.py`**: Builds focused `pallets/click` context prompts, strips `<think>...</think>` reasoning blocks first, and extracts `# FILE: <path>` multi-file replacements or unified diffs (`--- a/...` / `+++ b/...`).
- **`factory/db.py` & `factory/reports.py`**: SQLite persistence (`tasks`, `benchmark_runs`, `task_results`), head-to-head leaderboard and Model × Task matrix queries, and JSON/Markdown submission report generation.
- **`app.py` & `templates/index.html`**: Compact Flask + Tailwind CSS CDN + Chart.js dashboard with **Generate Tasks**, **Validate Tasks**, **Run Benchmark**, **Compare All Models**, **Export Report**, and an **Inspect** modal displaying `instruction.md`, `nop.log`, `oracle.log`, `mutation.log`, `reference_patch.diff`, and model execution traces.

---

## 2. The 5 New Feature-Development Tasks on `pallets/click`
All 5 tasks introduce new capabilities not present in upstream `pallets/click` `8.5.1` (`cf19179`):

1. **`click_option_groups`** (`src/click/core.py`, `src/click/__init__.py`)
   - Adds `OptionGroup(name, option_names, *, mutually_exclusive=False, required_together=False, required=False)` and `Command(..., option_groups=...)`.
   - Enforces mutual exclusivity and co-requirement in `Command.parse_args()` using `ctx.get_parameter_source()` so default values (`DEFAULT`, `DEFAULT_MAP`) do not trigger false conflicts.
2. **`click_help_json`** (`src/click/formatting.py`, `src/click/core.py`)
   - Adds `format_help_json(command, ctx)` and opt-in `Command(..., help_json=True)` exposing an eager `--help-json` flag that outputs structured command/parameter/subcommand JSON (`schema_version: "1.0"`) while preserving standard `--help` output by default.
3. **`click_cascading_envvar`** (`src/click/core.py`)
   - Adds declarative `envvar_prefix` and `cascade_envvar_prefix` on `Command`/`Group`, cascading prefixes automatically across nested groups (`app` → `db` → `connect` resolving `MY_APP_DB_POOL_CONNECT_HOST`) plus `Context.get_cascading_envvar_prefixes()`, with `cascade_envvar_prefix=False` and runtime `auto_envvar_prefix` override support.
4. **`click_chained_param_type`** (`src/click/types.py`, `src/click/__init__.py`)
   - Adds `ChainedParamType(stages, name=None, validators=None)` and fluent `ParamType.then(...)` / `ParamType.validate(...)` composition hooks, preserving `None` passthrough and `BadParameter` error reporting.
5. **`click_prompt_retry_policy`** (`src/click/termui.py`)
   - Extends `click.prompt()` with `max_retries: int | None = None` and `on_max_retries: Literal["abort", "default", "error"] = "abort"`, enforcing bounded retries across both type-conversion `UsageError`s and `confirmation_prompt` mismatches.

---

## 3. Harbor v0.25.x Anti-Leakage & Line-Ending Guarantees
- **Strict Separation**: `environment/Dockerfile` builds `pallets/click` at commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` and never copies `tests/` or `solution/` into the image. Only `instruction.md` is visible to the evaluated agent.
- **Unix `LF` (`\n`) Enforcement**: `solution/solve.sh` and `tests/test.sh` are written in binary UTF-8 with `\r\n` normalized to `\n` so they execute cleanly inside Linux containers even when generated on Windows.
- **Verifier Contract**: `tests/test.sh` executes both `tests/pass_to_pass.json` (existing Click regression nodes) and `tests/fail_to_pass.json` (`tests/test_feature.py` nodes) and writes `1.0` or `0.0` to `/logs/verifier/reward.txt`.

---

## 4. Zero-Docker Validation Pipeline (`nop`, `oracle`, `mutation`)
Because Docker Desktop and `git.exe` may not be present in local evaluation environments, `validate_task_harbor()` validates every task against fresh temporary copies of `repos/click` using `shutil.copytree`, `PYTHONPATH=<tmp>/src`, and `pytest`:
1. **`nop` Check**: Unmodified `repos/click` must pass `pass_to_pass.json` and fail `fail_to_pass.json` (`reward = 0.0`).
2. **`oracle` Check**: Reference `solution_files` applied over `repos/click` must pass both `pass_to_pass.json` and `fail_to_pass.json` (`reward = 1.0`).
3. **`mutation` Check**: A deliberately broken implementation (`mutation_files`) must fail `fail_to_pass.json` (`caught = True`, `reward = 0.0`), proving the feature tests are non-trivial.

All three logs (`nop.log`, `oracle.log`, `mutation.log`) and `summary.json` are saved to `validation_logs/<task_id>/` and persisted in `benchmark.db` for inspection in the Flask dashboard and export via `benchmark_report.json` / `BENCHMARK_SUMMARY.md`.
