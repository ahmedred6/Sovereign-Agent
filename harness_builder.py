from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Dict, Any, List, Optional


class EvaluatorV2:
    """
    Deterministic evaluator for routing + solution + artifact validation.

    Reward = 1 only if:
        route_correct
        AND solution_correct
        AND artifact_success
    Else reward = 0
    """

    # -----------------------------
    # PUBLIC ENTRYPOINT
    # -----------------------------
    def evaluate(
        self,
        task: Dict[str, Any],
        predicted_route: str,
        predicted_output: str,
        execution_result: Optional[Dict[str, Any]] = None,
        workdir: Optional[Path] = None,
    ) -> Dict[str, Any]:

        expected_route = task["expected_route"]
        expected_artifacts = task.get("expected_artifacts", [])
        eval_config = task.get("eval", {})

        # 1️⃣ Routing check
        route_correct = self._check_route(predicted_route, expected_route)

        # 2️⃣ Solution check
        solution_correct = self._check_solution(
            eval_config,
            predicted_output,
            execution_result,
        )

        # 3️⃣ Artifact check
        artifact_success = self._check_artifacts(
            expected_artifacts,
            workdir,
        )

        # 4️⃣ Final reward (strict binary)
        reward = 1 if (route_correct and solution_correct and artifact_success) else 0

        return {
            "reward": reward,
            "route_correct": route_correct,
            "solution_correct": solution_correct,
            "artifact_success": artifact_success,
            "expected_route": expected_route,
            "predicted_route": predicted_route,
        }

    # -----------------------------
    # ROUTE EVALUATION
    # -----------------------------
    def _check_route(self, predicted: str, expected: str) -> bool:
        if not predicted or not expected:
            return False
        return predicted.strip() == expected.strip()

    # -----------------------------
    # SOLUTION EVALUATION
    # -----------------------------
    def _check_solution(
        self,
        eval_config: Dict[str, Any],
        predicted_output: str,
        execution_result: Optional[Dict[str, Any]],
    ) -> bool:

        eval_type = eval_config.get("type")

        if eval_type == "exact_match":
            target = eval_config.get("target", "")
            return self._exact_match(predicted_output, target)

        elif eval_type == "contains_all":
            targets = eval_config.get("target", [])
            return self._contains_all(predicted_output, targets)

        elif eval_type == "json_match":
            target = eval_config.get("target", {})
            return self._json_match(predicted_output, target)

        else:
            # If no eval defined, treat as failure
            return False

    # -----------------------------
    # ARTIFACT VALIDATION
    # -----------------------------
    def _check_artifacts(
        self,
        expected_artifacts: List[str],
        workdir: Optional[Path],
    ) -> bool:

        if not expected_artifacts:
            return True  # no artifacts required

        if workdir is None:
            return False

        for artifact in expected_artifacts:
            if not (workdir / artifact).exists():
                return False

        return True

    # -----------------------------
    # MATCHING HELPERS
    # -----------------------------
    def _exact_match(self, pred: str, target: str) -> bool:
        if pred is None:
            return False
        return pred.strip().lower() == str(target).strip().lower()

    def _contains_all(self, pred: str, targets: List[str]) -> bool:
        if pred is None:
            return False
        pred_lower = pred.lower()
        return all(str(t).lower() in pred_lower for t in targets)

    def _json_match(self, pred: str, target: Dict[str, Any]) -> bool:
        """
        Extract last JSON object from predicted output and compare keys.
        Float comparison allows small tolerance.
        """

        parsed = self._extract_last_json(pred)
        if parsed is None:
            return False

        for key, expected_value in target.items():
            if key not in parsed:
                return False

            predicted_value = parsed[key]

            if isinstance(expected_value, float):
                if not isinstance(predicted_value, (int, float)):
                    return False
                if not math.isclose(predicted_value, expected_value, rel_tol=1e-6):
                    return False
            else:
                if predicted_value != expected_value:
                    return False
