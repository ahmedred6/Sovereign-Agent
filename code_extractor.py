from __future__ import annotations
import json
from typing import Any, Dict, List
from core.schemas import Task, ExecutionResult, Score


class Evaluator:
    def score(self, task: Task, exec_result: ExecutionResult) -> Score:
        # If blocked/timeout/error, treat as fail with no parsed result
        if exec_result["status"] in ("blocked", "timeout", "error"):
            return {
                "passed": False,
                "num_passed": 0,
                "total": len(task["tests"]),
                "mismatches": [],
                "raw": {"status": exec_result["status"], "stderr": exec_result["stderr"]}
            }

        raw = _parse_json_line(exec_result["stdout"])
        if raw is None:
            return {
                "passed": False,
                "num_passed": 0,
                "total": len(task["tests"]),
                "mismatches": [],
                "raw": {"status": "unparseable", "stdout": exec_result["stdout"], "stderr": exec_result["stderr"]}
            }

        mismatches = raw.get("mismatches", [])
        return {
            "passed": bool(raw.get("passed", False)),
            "num_passed": int(raw.get("num_passed", 0)),
            "total": int(raw.get("total", len(task["tests"]))),
            "mismatches": mismatches if isinstance(mismatches, list) else [],
            "raw": raw
        }


def _parse_json_line(s: str) -> Dict[str, Any] | None:
    s = (s or "").strip()
    if not s:
        return None
    # harness prints exactly one json object line; but be tolerant
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    for ln in reversed(lines):
        try:
            return json.loads(ln)
        except Exception:
            continue
    return None
