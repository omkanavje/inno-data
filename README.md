# AIDLC Coding Task Factory — Harbor v0.25.x / `pallets/click`

A Track 1 **Coding Task Factory** that generates Harbor v0.25.x feature-development benchmarks on the real **`pallets/click`** codebase (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` in `repos/click/`), validates every task locally without Docker or `git.exe` via **`nop`**, **`oracle`**, and **`mutation`** checks, evaluates local **Ollama** models (`tinyllama:latest`, `qwen2.5-coder`, etc.) with `<think>` trace stripping and a `pass_to_pass` regression guard, persists all data in **SQLite**, and visualizes results in a **Flask + Tailwind CSS CDN + Chart.js** dashboard.

## The 5 `pallets/click` Feature Tasks

1. **`click_option_groups`** (`src/click/core.py`, `src/click/__init__.py`) — Mutual-exclusive & required-together `OptionGroup` validation.
2. **`click_help_json`** (`src/click/formatting.py`, `src/click/core.py`) — Structured `--help-json` schema flag & `format_help_json`.
3. **`click_cascading_envvar`** (`src/click/core.py`) — Cascading declarative `envvar_prefix` inheritance across nested `Group` commands.
4. **`click_chained_param_type`** (`src/click/types.py`, `src/click/__init__.py`) — Chained multi-stage `ChainedParamType` transforms and `.then()` / `.validate()` hooks.
5. **`click_prompt_retry_policy`** (`src/click/termui.py`) — Configurable `max_retries` & `on_max_retries` (`"abort"`, `"default"`, `"error"`) policy on `click.prompt()`.

## Harbor v0.25.x Task Output (`generated_tasks/<task_id>/`)

Each task folder follows Harbor v0.25.x conventions:
- `instruction.md` — Agent-visible specification (no leaked tests or reference patch)
- `task.toml` — Harbor config pinning `base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"` and `https://github.com/pallets/click`
- `environment/Dockerfile` — Python + `pallets/click` at commit `cf19179` (`pip install -e . pytest`), excluding `tests/` and `solution/`
- `solution/solve.sh` — Unix `LF` (`\n`) script applying the reference patch
- `tests/test.sh`, `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json` — Unix `LF` verifier writing `1.0` or `0.0` to `/logs/verifier/reward.txt`

Validation proof logs (`nop.log`, `oracle.log`, `mutation.log`, `summary.json`) are saved under `validation_logs/<task_id>/`. See [TECHNICAL_EXPLANATION.md](TECHNICAL_EXPLANATION.md) for architecture details.

## Quick Start

```bash
pip install -r requirements.txt
ollama pull tinyllama
```

### 1. Generate & Validate Harbor Click Tasks (Zero-Docker)

```bash
python generate_tasks.py --count 5 --validate
```

### 2. Run Ollama Model Benchmarks

```bash
python run_benchmark.py --model tinyllama:latest
# Or benchmark all installed Ollama models:
python run_benchmark.py --all-models
```

### 3. Launch the Web Dashboard

```bash
python app.py
```

Open `http://127.0.0.1:5000` to generate/validate tasks, inspect `nop` / `oracle` / `mutation` logs, run **Compare All Models**, and click **Export Report** to download `benchmark_report.json` and `BENCHMARK_SUMMARY.md`.

### 4. Run Automated Factory Tests

```bash
python -m pytest tests/test_factory.py -v
```
