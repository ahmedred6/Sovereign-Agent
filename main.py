import streamlit as st
import json
from pathlib import Path
import pandas as pd
import subprocess

BASE_DIR = Path(__file__).resolve().parent.parent
METRICS_DIR = BASE_DIR / "metrics"
RUN_LOG_PATH = METRICS_DIR / "run_log.jsonl"
MEMORY_PATH = BASE_DIR / "memory" / "strategy_memory.json"

st.set_page_config(layout="wide")
st.title("🧠 Sovereign Agent — Competition Dashboard")

# -------------------------------------------------------
# Run Buttons
# -------------------------------------------------------

col1, col2 = st.columns(2)

with col1:
    if st.button("▶ Run Full Demo"):
        subprocess.run(["python", str(BASE_DIR / "main_v2.py")])

with col2:
    if st.button("🧪 Run Comparison"):
        subprocess.run(["python", str(BASE_DIR / "run_comparison_demo.py")])

st.divider()

# -------------------------------------------------------
# Load Data
# -------------------------------------------------------

def load_rows():
    if not RUN_LOG_PATH.exists():
        return pd.DataFrame()
    rows = []
    with open(RUN_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    return pd.DataFrame(rows)

df = load_rows()

if df.empty:
    st.info("Run the demo to generate results.")
    st.stop()

# -------------------------------------------------------
# Executive Summary
# -------------------------------------------------------

st.header("📊 Executive Summary")

baseline_df = df[df["mode"] == "baseline"]
adaptive_df = df[df["mode"] == "adaptive"]

def compute_accuracy(sub):
    return sub["route_correct"].mean() if not sub.empty else 0

baseline_acc = compute_accuracy(baseline_df)
adaptive_acc = compute_accuracy(adaptive_df)
improvement = adaptive_acc - baseline_acc

col1, col2, col3 = st.columns(3)

col1.metric("Baseline Accuracy", f"{baseline_acc:.2f}")
col2.metric("Adaptive Accuracy", f"{adaptive_acc:.2f}")
col3.metric("Improvement", f"{improvement:+.2f}")

st.divider()

# -------------------------------------------------------
# Cumulative Accuracy Curves
# -------------------------------------------------------

st.header("📈 Baseline vs Adaptive Learning")

def cumulative_accuracy(sub):
    correct = 0
    acc = []
    for i, val in enumerate(sub["route_correct"], start=1):
        if val:
            correct += 1
        acc.append(correct / i)
    return acc

col1, col2 = st.columns(2)

with col1:
    st.subheader("Baseline")
    if not baseline_df.empty:
        st.line_chart(cumulative_accuracy(baseline_df))

with col2:
    st.subheader("Adaptive")
    if not adaptive_df.empty:
        st.line_chart(cumulative_accuracy(adaptive_df))

st.divider()

# -------------------------------------------------------
# Route Selection Specialization
# -------------------------------------------------------

st.header("🎯 Route Selection Distribution")

route_counts = adaptive_df["chosen_route"].value_counts()
st.bar_chart(route_counts)

st.divider()

# -------------------------------------------------------
# Failure Analysis
# -------------------------------------------------------

st.header("⚠ Failure Distribution")

failures = adaptive_df[adaptive_df["route_correct"] == False]
fail_counts = failures["chosen_route"].value_counts()
st.bar_chart(fail_counts)

st.divider()

# -------------------------------------------------------
# Posterior Belief Snapshot
# -------------------------------------------------------

st.header("🧠 Posterior Beliefs")

if MEMORY_PATH.exists():
    mem = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    bandit = mem.get("bandit", {})

    means = {}
    for route, stats in bandit.items():
        s = stats["success"]
        f = stats["failure"]
        mean = (s + 1) / (s + f + 2)
        means[route] = mean

    st.bar_chart(pd.Series(means))

st.divider()

# -------------------------------------------------------
# Raw Log (Optional)
# -------------------------------------------------------

with st.expander("🔍 Raw Run Log"):
    st.dataframe(df)
