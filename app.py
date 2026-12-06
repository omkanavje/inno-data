"""Flask application and REST API for the Harbor v0.25.x / pallets/click Coding Task Factory."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from factory import DEFAULT_DB_PATH
from factory.db import (
    clear_legacy_non_click_tasks,
    get_dashboard_overview,
    get_run_results,
    init_db,
    list_tasks,
)
from factory.generator import (
    CLICK_REPO_DIR,
    DOMAINS,
    GENERATED_TASKS_DIR,
    generate_repo_tasks,
)
from factory.ollama_client import DEFAULT_OLLAMA_URL, check_ollama_health
from factory.reports import (
    build_benchmark_report_json,
    build_benchmark_summary_markdown,
)
from factory.runner import (
    VALIDATION_LOGS_DIR,
    run_all_models_benchmark,
    run_benchmark,
    validate_all_tasks,
)


def create_app(
    db_path: Path | str = DEFAULT_DB_PATH,
    ollama_url: str = DEFAULT_OLLAMA_URL,
    export_dir: Path | str = GENERATED_TASKS_DIR,
    click_dir: Path | str = CLICK_REPO_DIR,
    logs_dir: Path | str = VALIDATION_LOGS_DIR,
) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config["DB_PATH"] = Path(db_path)
    app.config["OLLAMA_URL"] = ollama_url
    app.config["EXPORT_DIR"] = Path(export_dir)
    app.config["CLICK_DIR"] = Path(click_dir)
    app.config["LOGS_DIR"] = Path(logs_dir)

    init_db(app.config["DB_PATH"])
    clear_legacy_non_click_tasks(db_path=app.config["DB_PATH"])
    if not list_tasks(db_path=app.config["DB_PATH"]):
        generate_repo_tasks(
            count=5,
            category="all",
            db_path=app.config["DB_PATH"],
            export_dir=app.config["EXPORT_DIR"],
            click_dir=app.config["CLICK_DIR"],
        )
        validate_all_tasks(
            db_path=app.config["DB_PATH"],
            click_dir=app.config["CLICK_DIR"],
            logs_dir=app.config["LOGS_DIR"],
        )

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/api/models")
    def api_models() -> Any:
        health = check_ollama_health(app.config["OLLAMA_URL"])
        status = 200 if health["ok"] else 503
        return jsonify(health), status

    @app.get("/api/overview")
    def api_overview() -> Any:
        run_id = request.args.get("run_id", type=int)
        health = check_ollama_health(app.config["OLLAMA_URL"])
        overview = get_dashboard_overview(
            run_id=run_id,
            model_metadata=health.get("model_details"),
            db_path=app.config["DB_PATH"],
        )
        overview["ollama"] = health
        overview["domains"] = list(DOMAINS)
        return jsonify(overview)

    @app.get("/api/result/<int:run_id>/<int:task_id>")
    def api_get_result(run_id: int, task_id: int) -> Any:
        rows = get_run_results(run_id, db_path=app.config["DB_PATH"])
        match = next((r for r in rows if r["task_id"] == task_id), None)
        if not match:
            return jsonify({"error": "Result not found"}), 404
        return jsonify(match)

    @app.post("/api/tasks/generate")
    def api_generate_tasks() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            count = max(1, min(10, int(data.get("count", 5))))
        except (TypeError, ValueError):
            return jsonify({"error": "count must be an integer between 1 and 10"}), 400

        category = str(data.get("category") or "all").strip()
        difficulty = str(data.get("difficulty") or "mixed").strip()
        auto_validate = bool(data.get("validate", True))

        try:
            created = generate_repo_tasks(
                count=count,
                category=category,
                difficulty=difficulty,
                db_path=app.config["DB_PATH"],
                export_dir=app.config["EXPORT_DIR"],
                click_dir=app.config["CLICK_DIR"],
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        validation_summary = None
        if auto_validate:
            reports = validate_all_tasks(
                db_path=app.config["DB_PATH"],
                click_dir=app.config["CLICK_DIR"],
                logs_dir=app.config["LOGS_DIR"],
            )
            validation_summary = {
                "validated_count": sum(1 for r in reports if r["validation_status"] == "Validated"),
                "rejected_count": sum(1 for r in reports if r["validation_status"] == "Rejected"),
                "total_count": len(reports),
            }

        return jsonify(
            {
                "generated_count": len(created),
                "task_ids": [t["task_id"] for t in created],
                "validation": validation_summary,
            }
        ), 201

    @app.post("/api/tasks/validate")
    def api_validate_tasks() -> Any:
        reports = validate_all_tasks(
            db_path=app.config["DB_PATH"],
            click_dir=app.config["CLICK_DIR"],
            logs_dir=app.config["LOGS_DIR"],
        )
        valid_count = sum(1 for r in reports if r["validation_status"] == "Validated")
        rejected_count = sum(1 for r in reports if r["validation_status"] == "Rejected")
        return jsonify(
            {
                "valid_count": valid_count,
                "rejected_count": rejected_count,
                "total_count": len(reports),
                "reports": reports,
            }
        )

    @app.post("/api/benchmark/run")
    def api_run_benchmark() -> Any:
        data = request.get_json(silent=True) or {}
        raw_models = data.get("models")
        if isinstance(raw_models, list) and raw_models:
            models = [str(m).strip() for m in raw_models if str(m).strip()]
        else:
            models = [str(data.get("model") or "tinyllama:latest").strip()]

        category = data.get("category") or None
        if category == "ALL":
            category = None

        health = check_ollama_health(app.config["OLLAMA_URL"])
        if not health["ok"]:
            return (
                jsonify(
                    {
                        "error": (
                            f"Ollama server is unreachable at {app.config['OLLAMA_URL']}: "
                            f"{health.get('error', 'connection failed')}"
                        )
                    }
                ),
                503,
            )

        try:
            summaries = []
            details = health.get("model_details", {})
            for model_name in models:
                meta = details.get(model_name, {})
                summary = run_benchmark(
                    model_name=model_name,
                    category=category,
                    base_url=app.config["OLLAMA_URL"],
                    model_family=meta.get("family", ""),
                    parameter_size=meta.get("parameter_size", ""),
                    db_path=app.config["DB_PATH"],
                    click_dir=app.config["CLICK_DIR"],
                )
                summaries.append(summary)
            latest = dict(summaries[-1])
            latest["runs"] = summaries
            return jsonify(latest), 200
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.post("/api/benchmark/compare-all")
    def api_compare_all() -> Any:
        data = request.get_json(silent=True) or {}
        category = data.get("category") or None
        if category == "ALL":
            category = None

        try:
            summaries = run_all_models_benchmark(
                category=category,
                base_url=app.config["OLLAMA_URL"],
                db_path=app.config["DB_PATH"],
                click_dir=app.config["CLICK_DIR"],
            )
            return jsonify({"models_count": len(summaries), "runs": summaries}), 200
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 503
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.get("/api/report/json")
    def api_report_json() -> Response:
        health = check_ollama_health(app.config["OLLAMA_URL"])
        report = build_benchmark_report_json(
            model_metadata=health.get("model_details"),
            db_path=app.config["DB_PATH"],
        )
        return Response(
            json.dumps(report, indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": "attachment; filename=benchmark_report.json"},
        )

    @app.get("/api/report/markdown")
    def api_report_markdown() -> Response:
        health = check_ollama_health(app.config["OLLAMA_URL"])
        report = build_benchmark_report_json(
            model_metadata=health.get("model_details"),
            db_path=app.config["DB_PATH"],
        )
        md_text = build_benchmark_summary_markdown(report)
        return Response(
            md_text,
            mimetype="text/markdown; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=BENCHMARK_SUMMARY.md"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=False)
