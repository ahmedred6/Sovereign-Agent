import json
import os
from typing import Dict, Any

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RUN_LOG_PATH = os.path.join(BASE_DIR, "metrics", "run_log.jsonl")

def _safe_div(a: float, b: float) -> float:
    return a / b if b != 0 else 0.0

def generate_summary() -> Dict[str, Any]:
    if not os.path.exists(RUN_LOG_PATH):
        raise FileNotFoundError(f"No run log found at: {RUN_LOG_PATH}")

    total = 0
    route_correct = 0
    solution_success = 0
    artifact_tasks = 0
    artifact_success = 0
    attempts_sum = 0

    with open(RUN_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total += 1
            obj = json.loads(line)

            if obj.get("route_correct") is True:
                route_correct += 1
            if obj.get("solution_success") is True:
                solution_success += 1

            attempts_sum += int(obj.get("attempt_number", 1))

            # artifact metrics
            expected_artifacts = obj.get("expected_artifacts", [])
            if expected_artifacts:
                artifact_tasks += 1
                if obj.get("artifacts_created") is True:
                    artifact_success += 1

    summary = {
        "total_tasks": total,
        "routing_accuracy": _safe_div(route_correct, total),
        "solution_success_rate": _safe_div(solution_success, total),
        "avg_attempts": _safe_div(attempts_sum, total),
        "artifact_task_success_rate": _safe_div(artifact_success, artifact_tasks),
        "artifact_tasks_count": artifact_tasks
    }

    return summary


if __name__ == "__main__":
    print(json.dumps(generate_summary(), indent=2))
