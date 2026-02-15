
import sys
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT))
from optimizer.strategy_manager import get_weights, snapshot_weights, log_task_result

print("Loaded weights:", get_weights())

snapshot_weights(run_id=0)

log_task_result({
    "task_id": "dummy_test",
    "expected_route": "respond_directly",
    "chosen_route": "respond_directly",
    "route_correct": True,
    "solution_success": True,
    "artifacts_created": False,
    "attempt_number": 1
})

print("Wrote snapshot + one log line. Check metrics/ folder.")
