from __future__ import annotations
import json
from pathlib import Path
import matplotlib.pyplot as plt


def load_events(run_dir: Path):
    events = []
    path = run_dir / "episode_log.jsonl"
    if not path.exists():
        return events
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            events.append(json.loads(line))
    return events


def plot_strategy_evolution(run_dir: Path, output_dir: Path):
    events = load_events(run_dir)

    steps = []
    top1 = []
    top2 = []
    top3 = []

    step = 0
    for e in events:
        if e.get("event") == "attempt" and e.get("top_strategies"):
            step += 1
            steps.append(step)
            ts = e["top_strategies"]
            top1.append(ts[0]["w"] if len(ts) > 0 else 0)
            top2.append(ts[1]["w"] if len(ts) > 1 else 0)
            top3.append(ts[2]["w"] if len(ts) > 2 else 0)

    if not steps:
        return

    plt.figure()
    plt.plot(steps, top1)
    plt.plot(steps, top2)
    plt.plot(steps, top3)
    plt.xlabel("Attempt")
    plt.ylabel("Strategy Weight")
    plt.title("Top Strategy Weight Evolution")
    output_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_dir / "strategy_evolution.png")
    plt.close()


def plot_error_distribution(memory_path: Path, output_dir: Path):
    data = json.loads(memory_path.read_text(encoding="utf-8"))
    error_stats = data.get("error_stats", {})

    if not error_stats:
        return

    labels = list(error_stats.keys())
    values = [error_stats[k] for k in labels]

    plt.figure()
    plt.bar(labels, values)
    plt.xticks(rotation=45)
    plt.ylabel("Count")
    plt.title("Error Distribution")
    output_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_dir / "error_distribution.png")
    plt.close()

def plot_difficulty_over_time(run_dir: Path, output_dir: Path):
    events = load_events(run_dir)

    steps = []
    diffs = []
    step = 0
    for e in events:
        if e.get("event") == "task_done":
            step += 1
            steps.append(step)
            diffs.append(e.get("difficulty", 0))

    if not steps:
        return

    plt.figure()
    plt.plot(steps, diffs)
    plt.xlabel("Task #")
    plt.ylabel("Difficulty")
    plt.title("Curriculum Difficulty Over Time")
    output_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_dir / "difficulty_over_time.png")
    plt.close()

def generate_all_charts(run_dir: Path, memory_path: Path):
    output_dir = run_dir / "charts"
    plot_strategy_evolution(run_dir, output_dir)
    plot_error_distribution(memory_path, output_dir)
    plot_difficulty_over_time(run_dir, output_dir)

