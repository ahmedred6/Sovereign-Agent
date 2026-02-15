from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
import time

from core.schemas import Task, FailureAnalysis, StrategyMemory
from core.logger import RunLogger


@dataclass
class OrchestratorConfig:
    max_retry: int = 1
    curriculum_enabled: bool = False
    curriculum_pass_threshold: float = 0.7
    curriculum_window_tasks: int = 5
    baseline_freeze_memory: bool = False  # baseline mode: do not update memory


class Orchestrator:
    def __init__(self, actor, sandbox, evaluator, analyzer, optimizer,
                 logger: Optional[RunLogger] = None):
        self.actor = actor
        self.sandbox = sandbox
        self.evaluator = evaluator
        self.analyzer = analyzer
        self.optimizer = optimizer
        self.logger = logger

    def run_with_memory(
        self,
        tasks: List[Task],
        memory: StrategyMemory,
        cfg: OrchestratorConfig,
        persist_memory: bool = False,
        store=None
    ) -> Dict[str, Any]:
        """
        Pure runner: uses provided memory object, optionally persists via store.save().
        Returns a dict with metrics + attempts + updated memory.
        """

        total_tasks = len(tasks)
        pass_count = 0
        total_attempts = 0
        attempts_payload: List[Dict[str, Any]] = []

        t0 = time.time()

        for task in tasks:
            task_passed = False
            last_fail: FailureAnalysis | None = None

            for attempt in range(0, cfg.max_retry + 1):
                total_attempts += 1

                actor_out = self.actor.generate(task, memory, attempt=attempt, last_fail=last_fail)

                if isinstance(actor_out, dict):
                    code = actor_out.get("content", "") or ""
                    token_usage = {
                        "prompt_tokens": actor_out.get("prompt_tokens"),
                        "completion_tokens": actor_out.get("completion_tokens"),
                        "total_tokens": actor_out.get("total_tokens"),
                    }
                else:
                    code = str(actor_out)
                    token_usage = {"prompt_tokens": None, "completion_tokens": None, "total_tokens": None}

                exec_res = self.sandbox.execute(code, task)
                score = self.evaluator.score(task, exec_res)

                reward = 1 if score["passed"] else 0
                fail_analysis = None

                # Adaptive learning (unless baseline freeze)
                if not cfg.baseline_freeze_memory:
                    if reward == 0:
                        fail_analysis = self.analyzer.analyze(task, exec_res, score)
                        memory = self.optimizer.update(memory, task, reward=0, fail=fail_analysis)
                        last_fail = fail_analysis
                    else:
                        memory = self.optimizer.update(memory, task, reward=1, fail=None)

                    if persist_memory and store is not None:
                        store.save(memory)
                else:
                    if reward == 0:
                        fail_analysis = self.analyzer.analyze(task, exec_res, score)
                        last_fail = fail_analysis

                attempt_record = {
                    "task_id": task["task_id"],
                    "difficulty": task.get("difficulty", 0),
                    "attempt": attempt,
                    "passed": score["passed"],
                    "num_passed": score["num_passed"],
                    "total": score["total"],
                    "mismatches": score.get("mismatches", []),
                    "exec_status": exec_res["status"],
                    "stderr": exec_res.get("stderr", ""),
                    "stdout": exec_res.get("stdout", ""),
                    "code": code,
                    "failure_class": (fail_analysis["error_class"] if fail_analysis else None),
                    "failure_fp": (fail_analysis["fingerprint"] if fail_analysis else None),
                    "failure_notes": (fail_analysis["notes"] if fail_analysis else None),
                    "token_usage": token_usage,
                    "top_strategies": self._top_strategies(memory, 5),
                    "mode": "baseline" if cfg.baseline_freeze_memory else "adaptive"
                }
                attempts_payload.append(attempt_record)

                if self.logger:
                    self.logger.log_event({"event": "attempt", **attempt_record})

                if score["passed"]:
                    task_passed = True
                    break

            if task_passed:
                pass_count += 1

            if self.logger:
                self.logger.log_event({
                    "event": "task_done",
                    "task_id": task["task_id"],
                    "difficulty": task.get("difficulty", 0),
                    "task_passed": task_passed,
                    "mode": "baseline" if cfg.baseline_freeze_memory else "adaptive"
                })

        duration_s = time.time() - t0
        metrics = {
            "total_tasks": total_tasks,
            "passed_tasks": pass_count,
            "success_rate": (pass_count / total_tasks) if total_tasks else 0.0,
            "total_attempts": total_attempts,
            "avg_attempts_per_task": (total_attempts / total_tasks) if total_tasks else 0.0,
            "duration_s": duration_s,
            "mode": "baseline" if cfg.baseline_freeze_memory else "adaptive",
        }

        if self.logger:
            self.logger.save_metrics(metrics)

        return {
            "metrics": metrics,
            "attempts": attempts_payload,
            "updated_memory": memory
        }

    def _top_strategies(self, memory: StrategyMemory, k: int):
        items = list((memory.get("strategies") or {}).items())
        items.sort(key=lambda x: x[1], reverse=True)
        return [{"name": n, "w": round(w, 3)} for n, w in items[:k]]



