from __future__ import annotations
import re
from typing import List
from core.schemas import Task, ExecutionResult, Score, FailureAnalysis


class FailureAnalyzer:
    """
    Phase 2: Simple, defensible taxonomy classifier.
    - Uses exec_status + stderr patterns + mismatch presence
    - Produces suggested strategy boosts
    """

    def analyze(self, task: Task, exec_result: ExecutionResult, score: Score) -> FailureAnalysis:
        status = exec_result["status"]
        stderr = (exec_result.get("stderr") or "").strip()
        raw = score.get("raw") or {}
        exc = raw.get("exception") or {}

        if status == "blocked":
            return self._pack("blocked", "blocked", ["don’t_overcomplicate"], "Blocked by AST safety policy.")
        if status == "timeout":
            return self._pack("timeout", "timeout", ["prefer_iterative_solution", "don’t_overcomplicate"], "Execution timed out.")
        if status == "error":
            return self._pack("unknown", "sandbox_error", ["don’t_overcomplicate"], "Sandbox error.")

        # If harness caught exception, classify by exception type / traceback
        if isinstance(exc, dict) and exc.get("type"):
            et = str(exc.get("type"))
            fp = f"exc:{et}"
            # common exceptions
            if et == "SyntaxError":
                return self._pack("syntax", fp, ["follow_function_signature_exactly"], "SyntaxError in generated code.")
            if et == "ModuleNotFoundError":
                return self._pack("import", fp, ["follow_function_signature_exactly"], "Missing/invalid import.")
            if et == "NameError":
                return self._pack("logic", fp, ["write_small_helpers", "add_sanity_tests"], "NameError (undefined variable/function).")
            if et == "TypeError":
                return self._pack("type", fp, ["validate_input_types", "handle_empty_inputs"], "TypeError (type mismatch).")
            if et == "IndexError":
                return self._pack("index", fp, ["check_edge_cases", "handle_empty_inputs"], "IndexError (bounds).")
            if et == "ValueError":
                return self._pack("value", fp, ["validate_input_types", "check_edge_cases"], "ValueError (unexpected value).")
            # fallback
            return self._pack("unknown", fp, ["don’t_overcomplicate"], f"Unhandled exception type: {et}")

        # No exception: mismatch means wrong logic, often edge cases
        mismatches = score.get("mismatches") or []
        if mismatches:
            # Heuristic: empty input / boundary input mismatch implies edge_case
            if any(self._is_edge_case_input(m.get("input")) for m in mismatches):
                return self._pack("edge_case", "mismatch:edge", ["check_edge_cases", "handle_empty_inputs"], "Output mismatch on edge-case inputs.")
            return self._pack("logic", "mismatch:logic", ["add_sanity_tests", "write_small_helpers"], "Output mismatch (logic error).")

        # If nothing else, unknown
        # Also capture stderr tail patterns if present
        if stderr:
            fp = "stderr:" + self._fingerprint_stderr(stderr)
            # quick pattern sniff
            if "SyntaxError" in stderr:
                return self._pack("syntax", fp, ["follow_function_signature_exactly"], "stderr indicates SyntaxError.")
            if "TypeError" in stderr:
                return self._pack("type", fp, ["validate_input_types"], "stderr indicates TypeError.")
        return self._pack("unknown", "unknown", ["don’t_overcomplicate"], "Could not classify failure.")

    def _pack(self, cls: str, fp: str, strategies: List[str], notes: str) -> FailureAnalysis:
        return {
            "error_class": cls,  # type: ignore
            "fingerprint": fp,
            "suggested_strategies": strategies,
            "notes": notes
        }

    def _fingerprint_stderr(self, stderr: str) -> str:
        # normalize locations/lines
        s = stderr
        s = re.sub(r'File ".*?"', 'File "<file>"', s)
        s = re.sub(r"line \d+", "line <n>", s)
        s = re.sub(r"\d+", "<n>", s)
        return s[-160:]

    def _is_edge_case_input(self, inp) -> bool:
        # crude but effective for demo
        if inp == "" or inp is None:
            return True
        if isinstance(inp, (list, tuple, dict, set)) and len(inp) == 0:
            return True
        return False
