from __future__ import annotations
import time
from pathlib import Path
from typing import Any, Dict
from core.utils import write_json


class RunLogger:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.run_dir / "episode_log.jsonl"

    def log_event(self, event: Dict[str, Any]) -> None:
        event = dict(event)
        event["ts"] = time.time()
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(_json_line(event) + "\n")

    def save_metrics(self, metrics: Dict[str, Any]) -> None:
        write_json(self.run_dir / "metrics.json", metrics)


def _json_line(obj: Dict[str, Any]) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)
