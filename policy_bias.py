from __future__ import annotations
import subprocess
import time
import tempfile
from pathlib import Path
from core.schemas import Task, ExecutionResult
from execution.ast_guard import check_code_safety
from execution.harness_builder import build_harness
from typing import Any, Dict
from execution.code_extractor import extract_python_code

class Sandbox:
    def __init__(self, timeout_s: int = 5):
        self.timeout_s = timeout_s

    def execute_v2(self, code: str, task: Dict[str, Any]):

        import tempfile
        import subprocess
        import time
        from pathlib import Path

        start = time.time()

        with tempfile.TemporaryDirectory(prefix="agent_v2_") as td:
            workdir = Path(td)

            # 1️⃣ Write embedded files
            if "inputs" in task and "files" in task["inputs"]:
                for f in task["inputs"]["files"]:
                    (workdir / f["path"]).write_text(f["content"], encoding="utf-8")

            # 2️⃣ Write solution file
            solution_path = workdir / "solution.py"
            solution_path.write_text(code, encoding="utf-8")

            try:
                proc = subprocess.run(
                    ["python", str(solution_path)],
                    cwd=str(workdir),
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                runtime_ms = int((time.time() - start) * 1000)

                return {
                    "status": "pass" if proc.returncode == 0 else "fail",
                    "stdout": proc.stdout.strip(),
                    "stderr": proc.stderr.strip(),
                    "runtime_ms": runtime_ms,
                    "workdir": workdir
                }

            except Exception as e:
                return {
                    "status": "error",
                    "stdout": "",
                    "stderr": str(e),
                    "runtime_ms": 0,
                    "workdir": workdir
                }

        