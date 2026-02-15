
from __future__ import annotations
import shutil
from pathlib import Path
from datetime import datetime
import yaml
import sys
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT))

from tasks.loader import load_task_bank
from agents.actor import Actor
from agents.failure_analyzer import FailureAnalyzer
from agents.optimizer import Optimizer
from execution.sandbox import Sandbox
from evaluation.evaluator import Evaluator
from memory.store import MemoryStore
from core.logger import RunLogger
from core.orchestrator import Orchestrator, OrchestratorConfig
from reporting.charts import generate_all_charts


def run_episode(label: str, root: Path, cfg: dict, baseline_freeze_memory: bool):
    run_id = f"{label}_{datetime.now().strftime('%H%M%S')}"
    run_dir = root / cfg["runs_dir"] / run_id

    tasks = load_task_bank(root / cfg["task_bank_path"])

    actor = Actor()
    analyzer = FailureAnalyzer()
    optimizer = Optimizer()

    sandbox = Sandbox(timeout_s=int(cfg.get("timeout_s", 5)))
    evaluator = Evaluator()
    store = MemoryStore(root / cfg["memory_path"])
    logger = RunLogger(run_dir)

    orch_cfg = OrchestratorConfig(
        max_retry=int(cfg.get("max_retry", 1)),
        curriculum_enabled=bool(cfg.get("curriculum_enabled", True)),
        curriculum_pass_threshold=float(cfg.get("curriculum_pass_threshold", 0.7)),
        curriculum_window_tasks=int(cfg.get("curriculum_window_tasks", 5)),
        baseline_freeze_memory=baseline_freeze_memory
    )

    orch = Orchestrator(actor, sandbox, evaluator, analyzer, optimizer, store, logger, orch_cfg)
    metrics = orch.run(tasks)

    generate_all_charts(run_dir, root / cfg["memory_path"])
    return metrics, run_dir


def main():
    root = Path(__file__).parent.parent
    cfg = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))

    memory_path = root / cfg["memory_path"]

    # Backup current memory as baseline reset point
    baseline_backup = root / "memory" / "baseline_backup.json"
    shutil.copy(memory_path, baseline_backup)

    print("=== RUN 1: BASELINE (Frozen Memory) ===")
    shutil.copy(baseline_backup, memory_path)
    m1, d1 = run_episode("baseline", root, cfg, baseline_freeze_memory=True)

    print("\n=== RUN 2: ADAPTIVE (Learning Enabled) ===")
    shutil.copy(baseline_backup, memory_path)
    m2, d2 = run_episode("adaptive", root, cfg, baseline_freeze_memory=False)

    print("\n=== COMPARISON (Direction C) ===")
    for k in ["success_rate", "avg_attempts_per_task", "avg_difficulty", "max_difficulty_reached"]:
        print(f"{k}: baseline={m1.get(k)}  adaptive={m2.get(k)}  delta={(m2.get(k,0)-m1.get(k,0))}")

    print("\nArtifacts:")
    print("Baseline:", d1.resolve())
    print("Adaptive:", d2.resolve())
    print("Memory (final adaptive):", memory_path.resolve())


if __name__ == "__main__":
    main()

