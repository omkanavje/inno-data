"""CLI entrypoint to validate Harbor click tasks and benchmark one or all Ollama models."""

from __future__ import annotations

import argparse
import json

from factory.db import clear_legacy_non_click_tasks, init_db, list_tasks
from factory.generator import generate_repo_tasks
from factory.ollama_client import check_ollama_health
from factory.runner import run_benchmark, validate_all_tasks


def main() -> None:
    parser = argparse.ArgumentParser(description="AIDLC Harbor Click Task Factory Benchmark CLI")
    parser.add_argument(
        "--model",
        default="tinyllama:latest",
        help="Comma-separated Ollama model name(s), e.g. tinyllama:latest,qwen2.5-coder:7b",
    )
    parser.add_argument(
        "--all-models",
        action="store_true",
        help="Query Ollama /api/tags and sequentially benchmark all locally installed models",
    )
    parser.add_argument("--category", default=None, help="Optional domain/category filter")
    parser.add_argument("--validate-only", action="store_true", help="Only run zero-Docker nop/oracle/mutation validation")
    args = parser.parse_args()

    init_db()
    clear_legacy_non_click_tasks()
    if not list_tasks():
        generate_repo_tasks(count=5, category="all")

    reports = validate_all_tasks()
    valid_count = sum(1 for r in reports if r["validation_status"] == "Validated")
    print(f"[Zero-Docker Gate] Validated {valid_count}/{len(reports)} Harbor tasks:")
    for r in reports:
        detail = r["rejection_reason"] or (
            f"nop={r['nop_reward']}, oracle={r['oracle_reward']}, mutation_caught={r['mutation_caught']}, Rigor={r['rigor_score']}/100"
        )
        print(f"  - {r['task_id']}: {r['validation_status']} ({detail})")

    if args.validate_only:
        return

    health = check_ollama_health()
    if not health["ok"]:
        raise SystemExit(f"Ollama unreachable: {health.get('error')}")
    print(f"[Ollama] Connected. Available models: {', '.join(health['models'])}")

    if args.all_models:
        models = list(health["models"])
        if not models:
            raise SystemExit("No models found in Ollama /api/tags.")
    else:
        models = [m.strip() for m in args.model.split(",") if m.strip()]

    summaries = []
    for idx, model_name in enumerate(models, start=1):
        print(f"[Benchmark {idx}/{len(models)}] Running model={model_name} ...", flush=True)
        meta = health.get("model_details", {}).get(model_name, {})
        summary = run_benchmark(
            model_name=model_name,
            category=args.category,
            model_family=meta.get("family", ""),
            parameter_size=meta.get("parameter_size", ""),
        )
        summaries.append(summary)
        print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
