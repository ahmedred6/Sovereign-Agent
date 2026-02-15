from __future__ import annotations
import json
from pathlib import Path
from core.schemas import Task
def extract_function_name(signature: str) -> str:
    # expects something like "def add_one(x):"
    signature = signature.strip()
    if not signature.startswith("def"):
        raise ValueError("Invalid function signature")
    name_part = signature[4:]  # remove "def "
    name = name_part.split("(")[0].strip()
    return name


def build_harness(workdir: Path, task: Task, code: str) -> Path:
    """
    Creates:
    - solution.py (user code)
    - harness.py (test runner)
    Returns harness path.
    """
    solution_path = workdir / "solution.py"
    harness_path = workdir / "harness.py"

    solution_path.write_text(code, encoding="utf-8")

    # Embed tests as JSON literal to avoid parsing issues
    tests_json = json.dumps(task["tests"], ensure_ascii=False)
    fn_name = extract_function_name(task["function_signature"])

    harness = f"""import json
import traceback

RESULT = {{
"passed": False,
"num_passed": 0,
"total": 0,
"mismatches": [],
"exception": None
}}

try:
    import solution
    fn_name = {fn_name!r}
    func = getattr(solution, fn_name, None)
    if func is None:
        raise AttributeError(f"solution.{{fn_name}} not found")

    tests = json.loads({tests_json!r})
    RESULT["total"] = len(tests)

    for t in tests:
        inp = t.get("input")
        expected = t.get("expected")
        if isinstance(inp, dict):
            got = func(**inp)
        elif isinstance(inp, (list, tuple)):
            got = func(*inp)
        else:
            got = func(inp)

        if got == expected:
            RESULT["num_passed"] += 1
        else:
            RESULT["mismatches"].append({{
                "input": inp,
                "expected": expected,
                "got": got
            }})

    RESULT["passed"] = (RESULT["num_passed"] == RESULT["total"])

except Exception as e:
    RESULT["exception"] = {{
        "type": type(e).__name__,
        "msg": str(e),
        "trace": traceback.format_exc(limit=8)
    }}

print(json.dumps(RESULT, ensure_ascii=False))
    """
    
    print("DEBUG SIGNATURE:", task["function_signature"])
    print("DEBUG FN NAME:", fn_name)
    print("DEBUG task['tests'] TYPE:", type(task["tests"]))
    print("DEBUG task['tests'] VALUE:", task["tests"])

    harness_path.write_text(harness.strip() + "\n", encoding="utf-8")
    return harness_path
