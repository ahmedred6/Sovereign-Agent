from __future__ import annotations
from typing import Dict, List, Tuple

import sys
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT))
from core.schemas import StrategyMemory, Task, FailureAnalysis


DEFAULT_STRATEGIES: Dict[str, float] = {
    "check_edge_cases": 0.50,
    "validate_input_types": 0.45,
    "handle_empty_inputs": 0.45,
    "avoid_recursion_if_not_needed": 0.40,
    "prefer_iterative_solution": 0.45,
    "write_small_helpers": 0.35,
    "add_sanity_tests": 0.35,
    "trace_with_prints_when_stuck": 0.20,
    "follow_function_signature_exactly": 0.60,
    "don’t_overcomplicate": 0.40
}


class Optimizer:
    """
    Phase 2: Weight-based policy evolution.
    - On success: reinforce top strategies slightly
    - On failure: boost suggested strategies, decay unrelated ones slightly
    - Update error_stats counts
    """
    def __init__(self, alpha: float = 0.03, beta: float = 0.06, gamma: float = 0.02):
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma

    def update(self, memory: StrategyMemory, task: Task, reward: int,
               fail: FailureAnalysis | None) -> StrategyMemory:
        mem = self._ensure_defaults(memory)

        strategies = mem["strategies"]
        error_stats = mem["error_stats"]

        # (Optional) you can later use task tags to bias updates.
        top3 = [k for k, _ in self._topk(strategies, 3)]

        if reward == 1:
            for k in top3:
                strategies[k] = self._clamp(strategies.get(k, 0.0) + self.alpha)
        else:
            if fail:
                cls = fail["error_class"]
                error_stats[cls] = int(error_stats.get(cls, 0)) + 1

                boosts = set(fail.get("suggested_strategies", []))
                for k in boosts:
                    strategies[k] = self._clamp(strategies.get(k, 0.0) + self.beta)

                # gentle decay of non-boosted strategies to make evolution visible
                for k in list(strategies.keys()):
                    if k not in boosts:
                        strategies[k] = self._clamp(strategies[k] - self.gamma * 0.25)

        mem["strategies"] = self._renormalize(mem["strategies"])
        mem["error_stats"] = error_stats
        return mem

    def _ensure_defaults(self, memory: StrategyMemory) -> StrategyMemory:
        if "strategies" not in memory or not isinstance(memory["strategies"], dict):
            memory["strategies"] = {}
        if "error_stats" not in memory or not isinstance(memory["error_stats"], dict):
            memory["error_stats"] = {}
        if "tag_strategy_affinity" not in memory or not isinstance(memory["tag_strategy_affinity"], dict):
            memory["tag_strategy_affinity"] = {}

        for k, v in DEFAULT_STRATEGIES.items():
            memory["strategies"].setdefault(k, float(v))

        memory.setdefault("version", 1)
        return memory

    def _topk(self, d: Dict[str, float], k: int) -> List[Tuple[str, float]]:
        return sorted(d.items(), key=lambda x: x[1], reverse=True)[:k]

    def _clamp(self, x: float) -> float:
        if x < 0.0:
            return 0.0
        if x > 1.0:
            return 1.0
        return x

    def _renormalize(self, d: Dict[str, float]) -> Dict[str, float]:
        # keep weights within [0,1] and avoid all collapsing
        # normalize softly around mean to keep separation visible
        vals = list(d.values())
        if not vals:
            return d
        mn = min(vals)
        mx = max(vals)
        if mx - mn < 1e-9:
            return d
        # scale into [0.15, 0.95] for nicer visuals
        out: Dict[str, float] = {}
        for k, v in d.items():
            z = (v - mn) / (mx - mn)
            out[k] = 0.15 + 0.80 * z
        return out
