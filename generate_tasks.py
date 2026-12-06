"""CLI tool to generate Harbor v0.25.x tasks on repos/click and run zero-Docker validation."""

from __future__ import annotations

import argparse
import shutil

from factory.db import clear_legacy_non_click_tasks, init_db, list_tasks
from factory.generator import DOMAINS, GENERATED_TASKS_DIR, generate_repo_tasks
from factory.runner import validate_all_tasks


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Harbor v0.25.x feature tasks on repos/click and validate locally."
    )
    parser.add_argument("--count", type=int, default=5, help="Number of tasks to generate (default: 5)")
    parser.add_argument(
        "--category",
        default="all",
        help=f"Domain filter: 'all' or one of: {', '.join(DOMAINS)}",
    )
    parser.add_argument(
        "--difficulty",
        default="mixed",
        choices=["mixed", "Easy", "Medium", "Hard"],
        help="Difficulty mode (default: mixed)",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run zero-Docker nop, oracle, and mutation validation checks",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip validation after generation",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Remove existing generated tasks before generating a clean set",
    )
    args = parser.parse_args()

    init_db()
    removed = clear_legacy_non_click_tasks()
    if removed:
        print(f"[Task Factory] Cleared {removed} legacy synthetic/toy tasks.")

    if args.fresh:
        from factory.db import get_connection
        with get_connection() as conn:
            conn.execute("DELETE FROM tasks")
        if GENERATED_TASKS_DIR.exists():
            shutil.rmtree(GENERATED_TASKS_DIR, ignore_errors=True)
    else:
        active_ids = {t["task_id"] for t in list_tasks()}
        if GENERATED_TASKS_DIR.exists():
            for child in GENERATED_TASKS_DIR.iterdir():
                if child.is_dir() and child.name not in active_ids:
                    shutil.rmtree(child, ignore_errors=True)

    tasks = generate_repo_tasks(
        count=args.count,
        category=args.category,
        difficulty=args.difficulty,
    )
    print(f"[Harbor Generator] Exported {len(tasks)} Harbor v0.25.x tasks under generated_tasks/:")
    for t in tasks:
        print(f"  - {t['task_id']} | {t['category']} | {t['difficulty']} -> {t['repo_dir']}")

    should_validate = args.validate or not args.no_validate
    if should_validate:
        reports = validate_all_tasks()
        valid_cnt = sum(1 for r in reports if r["validation_status"] == "Validated")
        print(f"[Zero-Docker Gate] Validated {valid_cnt}/{len(reports)} tasks:")
        for r in reports:
            print(
                f"  - {r['task_id']}: {r['validation_status']} "
                f"(nop={r['nop_reward']}, oracle={r['oracle_reward']}, "
                f"mutation_caught={r['mutation_caught']}, Rigor={r['rigor_score']}/100)"
            )


if __name__ == "__main__":
    main()
