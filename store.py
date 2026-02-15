import sys
import math
import json
import os
from pathlib import Path
from typing import Dict, Any

ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT))

from learning.strategy_manager import get_weights, set_weights  # noqa: E402


# Map route to weight key
ROUTE_TO_WEIGHT = {
    "write_and_run_code": "prefer_code_execution",
    "respond_directly": "avoid_unnecessary_code",
    "ask_clarifying_question": "ask_clarification_when_ambiguous",
}

# ---- Hyperparameters ----
BASE_DELTA = 0.03
MIN_DELTA = 0.005
DECAY = 0.02
BASELINE = 0.5

RUN_LOG_PATH = ROOT / "learning" / "metrics" / "run_log.jsonl"


# ---------------------------------------------------
# Utility: Softmax normalization (stability)
# ---------------------------------------------------
def softmax_normalize(weights: Dict[str, float]) -> Dict[str, float]:
    exps = {k: math.exp(v) for k, v in weights.items()}
    total = sum(exps.values())
    return {k: exps[k] / total for k in weights}


# ---------------------------------------------------
# Utility: Baseline decay
# ---------------------------------------------------
def apply_decay(weights: Dict[str, float]) -> Dict[str, float]:
    return {
        k: (1 - DECAY) * v + DECAY * BASELINE
        for k, v in weights.items()
    }


# ---------------------------------------------------
# Utility: Compute recent routing accuracy
# ---------------------------------------------------
def load_recent_accuracy(window: int = 30) -> float:
    if not RUN_LOG_PATH.exists():
        return 0.0

    rows = []
    with open(RUN_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue

    if not rows:
        return 0.0

    recent = rows[-window:]
    correct = sum(1 for r in recent if r.get("route_correct"))
    return correct / len(recent)


# ---------------------------------------------------
# Main Update Function
# ---------------------------------------------------
def update_strategy_from_result(
    result: Dict[str, Any],
    learning_enabled: bool = True
) -> Dict[str, float]:

    context = result.get("context", "global")
    weights = get_weights(context)

    chosen_route = result.get("chosen_route")
    expected_route = result.get("expected_route")
    route_correct = bool(result.get("route_correct", False))

    chosen_key = ROUTE_TO_WEIGHT.get(chosen_route)
    expected_key = ROUTE_TO_WEIGHT.get(expected_route)

    # ---------------------------------------------------
    # Adaptive Learning Rate (Annealing)
    # ---------------------------------------------------
    recent_acc = load_recent_accuracy(window=30)

    # Slow down as accuracy increases
    delta = max(MIN_DELTA, BASE_DELTA * (1.0 - recent_acc))

    # Hard freeze if highly stable
    if recent_acc > 0.75:
        return weights

    # ---------------------------------------------------
    # ROUTER UPDATE (only based on routing signal)
    # ---------------------------------------------------
    if route_correct:
        if chosen_key:
            weights[chosen_key] += delta
    else:
        if chosen_key:
            weights[chosen_key] -= delta
        if expected_key:
            weights[expected_key] += delta

    # ---------------------------------------------------
    # SOLVER SIGNAL (separate from routing)
    # Only influences decomposition, not routing bias
    # ---------------------------------------------------
    if result.get("solution_success") is False:
        if "decompose_complex_problem" in weights:
            weights["decompose_complex_problem"] += delta / 2

    # ---------------------------------------------------
    # Stabilization
    # ---------------------------------------------------
    weights = apply_decay(weights)
    weights = softmax_normalize(weights)

    if learning_enabled:
        set_weights(weights, context)

    return weights


