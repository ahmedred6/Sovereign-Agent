import os
import json
import uuid
import subprocess
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

# -----------------------------
# Paths
# -----------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
METRICS_DIR = os.path.join(BASE_DIR, "sovereign_agent", "metrics")
MEMORY_PATH = os.path.join(BASE_DIR, "sovereign_agent", "memory", "strategy_memory.json")

SUMMARY_PATH = os.path.join(METRICS_DIR, "judge_summary.txt")
HISTORY_JSONL = os.path.join(METRICS_DIR, "strategy_history.jsonl")
RUN_LOG_JSONL = os.path.join(METRICS_DIR, "run_log.jsonl")
PLOT_PATH = os.path.join(METRICS_DIR, "strategy_evolution.png")

LOGO_PATH = os.path.join(BASE_DIR, "assets", "logo.png")

# -----------------------------
# Page config
# -----------------------------
st.set_page_config(
    page_title="Sovereign Agent Dashboard",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------
# Premium Dark Navy Theme (white text)
# -----------------------------
st.markdown(
    """
<style>
.stApp {
  background: linear-gradient(180deg, #071326 0%, #0a1b34 45%, #0d2242 100%);
}
.block-container { padding-top: 1.2rem; padding-bottom: 2.5rem; }

h1, h2, h3, h4 { color: #ffffff; letter-spacing: -0.02em; }
h1 { font-size: 2.1rem; font-weight: 750; }
h2 { font-size: 1.4rem; font-weight: 700; }
h3 { font-size: 1.15rem; font-weight: 700; }

.muted { color: rgba(255,255,255,0.65); font-size: 0.95rem; }

.card {
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 10px 28px rgba(0,0,0,0.45);
  border-radius: 16px;
  padding: 16px 18px;
  backdrop-filter: blur(14px);
}

.pill {
  display: inline-block;
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 0.82rem;
  border: 1px solid rgba(255,255,255,0.12);
  background: rgba(255,255,255,0.06);
  color: #ffffff;
}

.kpi { font-size: 1.65rem; font-weight: 800; line-height: 1.1; margin: 2px 0; color: #ffffff; }
.kpi-label { font-size: 0.86rem; color: rgba(255,255,255,0.65); }

.stButton > button {
  border-radius: 12px;
  padding: 0.60rem 0.90rem;
  border: 1px solid rgba(255,255,255,0.18);
  background: rgba(255,255,255,0.08);
  color: #ffffff;
  font-weight: 600;
}
.stButton > button:hover { border-color: rgba(255,255,255,0.35); background: rgba(255,255,255,0.14); }

.stTabs [data-baseweb="tab"] { font-weight: 650; color: #ffffff; }

pre {
  border-radius: 14px !important;
  border: 1px solid rgba(255,255,255,0.18) !important;
  background: rgba(255,255,255,0.05) !important;
  color: #ffffff !important;
}

section[data-testid="stSidebar"] {
  background: rgba(255,255,255,0.04);
  border-right: 1px solid rgba(255,255,255,0.08);
}
</style>
""",
    unsafe_allow_html=True,
)

# -----------------------------
# Helpers
# -----------------------------
def file_exists(path: str) -> bool:
    return path and os.path.exists(path) and os.path.isfile(path)

def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def read_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def read_jsonl(path: str) -> pd.DataFrame:
    if not file_exists(path):
        return pd.DataFrame()
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return pd.DataFrame(rows)

def run_demo_pipeline():
    subprocess.run(["python", "sovereign_agent/run_comparison_demo.py"], check=False)
    subprocess.run(["python", "sovereign_agent/reporting/plot_strategy_evolution.py"], check=False)
    subprocess.run(["python", "sovereign_agent/reporting/judge_summary.py"], check=False)

def parse_improvement_from_summary(summary_text: str):
    imp_abs = None
    imp_rel = None
    for line in summary_text.splitlines():
        if "IMPROVEMENT:" in line:
            try:
                part = line.split("IMPROVEMENT:")[1].strip()
                abs_str = part.split("absolute")[0].strip()
                imp_abs = float(abs_str.replace("+", "").strip())
                rel_part = part.split("(")[1].split("%")[0].strip()
                imp_rel = float(rel_part)
            except Exception:
                pass
    return imp_abs, imp_rel

def safe_float(x, nd=3):
    return "—" if x is None else f"{x:.{nd}f}"

def safe_percent(x):
    return "—" if x is None else f"{x:.1f}%"

# -----------------------------
# AI CALL (PLUGGABLE)
# Replace this with your real agent later.
# -----------------------------
def call_agent(prompt: str, chat_state: dict) -> str:
    """
    PLUG POINT:
    - If you have a local agent runner: call it here
    - If you use an API: call it here
    For now, we return a professional stub response.
    """
    # A nice “demo style” response that looks real:
    return (
        "Acknowledged. I will respond using the current strategy policy and log outcomes for learning. "
        "If you want, specify the task context (coding, creative, ambiguous) and the expected artifact type."
        f"\n\nUser prompt: {prompt}"
    )

# -----------------------------
# Session State: Chats
# -----------------------------
if "chats" not in st.session_state:
    # chats: {chat_id: {"name":..., "messages":[{"role":"user/assistant","content":...}], "created":...}}
    st.session_state.chats = {}
if "active_chat_id" not in st.session_state:
    st.session_state.active_chat_id = None

def create_chat(name: str = None):
    chat_id = str(uuid.uuid4())[:8]
    if not name:
        name = f"Chat {len(st.session_state.chats) + 1}"
    st.session_state.chats[chat_id] = {
        "name": name,
        "messages": [],
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    st.session_state.active_chat_id = chat_id

def delete_chat(chat_id: str):
    if chat_id in st.session_state.chats:
        del st.session_state.chats[chat_id]
    # Reset active chat if needed
    if st.session_state.active_chat_id == chat_id:
        st.session_state.active_chat_id = next(iter(st.session_state.chats), None)

# -----------------------------
# Sidebar (Controls + Chat manager)
# -----------------------------
st.sidebar.markdown("## Control Center")
st.sidebar.markdown('<div class="muted">Run experiments, manage chats, and inspect metrics.</div>', unsafe_allow_html=True)

run_clicked = st.sidebar.button("Run Demo Pipeline", use_container_width=True)
refresh_clicked = st.sidebar.button("Refresh View", use_container_width=True)

st.sidebar.markdown("---")
st.sidebar.markdown("## Chats")

new_chat_name = st.sidebar.text_input("New chat name", value="", placeholder="e.g., Demo with judges")
colA, colB = st.sidebar.columns(2)
if colA.button("Create", use_container_width=True):
    create_chat(new_chat_name.strip() if new_chat_name.strip() else None)
if colB.button("Delete", use_container_width=True):
    if st.session_state.active_chat_id:
        delete_chat(st.session_state.active_chat_id)

# chat selector
chat_ids = list(st.session_state.chats.keys())
chat_labels = [st.session_state.chats[c]["name"] for c in chat_ids]
if chat_ids:
    selected = st.sidebar.selectbox("Select chat", options=list(range(len(chat_ids))), format_func=lambda i: chat_labels[i])
    st.session_state.active_chat_id = chat_ids[selected]
else:
    st.sidebar.info("No chats yet. Create one to start.")
    if st.sidebar.button("Create default chat", use_container_width=True):
        create_chat()

st.sidebar.markdown("---")
show_raw_files = st.sidebar.checkbox("Show raw artifacts panel", value=False)
auto_load = st.sidebar.checkbox("Auto-load latest artifacts", value=True)

if run_clicked:
    with st.spinner("Running demo pipeline..."):
        run_demo_pipeline()
    st.sidebar.success("Completed.")
if refresh_clicked:
    st.rerun()

# -----------------------------
# Load artifacts
# -----------------------------
summary_text = read_text(SUMMARY_PATH) if (auto_load and file_exists(SUMMARY_PATH)) else ""
history_df = read_jsonl(HISTORY_JSONL) if auto_load else pd.DataFrame()
run_log_df = read_jsonl(RUN_LOG_JSONL) if auto_load else pd.DataFrame()
memory_data = read_json(MEMORY_PATH) if (auto_load and file_exists(MEMORY_PATH)) else {}

imp_abs, imp_rel = parse_improvement_from_summary(summary_text) if summary_text else (None, None)
tasks_count = int(run_log_df.shape[0]) if not run_log_df.empty else 0
contexts_count = len(memory_data.get("contexts", {})) if isinstance(memory_data.get("contexts"), dict) else 0

# -----------------------------
# Header
# -----------------------------
last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

header_left, header_right = st.columns([3, 1])
with header_left:
    st.markdown(
        f"""
<div class="card">
  <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:12px;">
    <div>
      <div style="font-size:0.9rem; color:rgba(255,255,255,0.70);">Self-Improving Agent Dashboard</div>
      <div style="font-size:1.65rem; font-weight:800; margin-top:2px; color:#e6f0ff;">Sovereign Agent</div>
      <div class="muted" style="margin-top:6px;">
        Strategy learning with measurable improvement and context-aware behavior.
      </div>
    </div>
    <div style="text-align:right;">
      <div class="pill">Status: Ready</div>
      <div style="margin-top:8px; font-size:0.82rem; color:#ffffff;">Updated: {last_updated}</div>
    </div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )

with header_right:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    if file_exists(LOGO_PATH):
        st.image(LOGO_PATH, use_column_width=True)
    else:
        st.markdown('<div class="muted">Place logo at <code>assets/logo.png</code></div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

st.write("")

# -----------------------------
# KPI Row
# -----------------------------
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        f"""
<div class="card">
  <div class="kpi-label">Improvement (absolute)</div>
  <div class="kpi">{safe_float(imp_abs, 3)}</div>
  <div class="muted">Routing accuracy gain</div>
</div>
""",
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""
<div class="card">
  <div class="kpi-label">Improvement (relative)</div>
  <div class="kpi">{safe_percent(imp_rel)}</div>
  <div class="muted">Relative uplift</div>
</div>
""",
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""
<div class="card">
  <div class="kpi-label">Tasks logged</div>
  <div class="kpi">{tasks_count}</div>
  <div class="muted">From run_log.jsonl</div>
</div>
""",
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""
<div class="card">
  <div class="kpi-label">Contexts learned</div>
  <div class="kpi">{contexts_count}</div>
  <div class="muted">Context profiles</div>
</div>
""",
        unsafe_allow_html=True,
    )

st.write("")

# -----------------------------
# Main Tabs (including Chat + Test Lab)
# -----------------------------
tab_overview, tab_chat, tab_testlab, tab_learning, tab_context, tab_logs = st.tabs(
    ["Overview", "Chat", "Test Lab", "Learning Analytics", "Contextual Bandit", "Run Logs"]
)

# -----------------------------
# Overview
# -----------------------------
with tab_overview:
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("System summary")
        st.markdown(
            """
- The agent records outcomes after each task and updates strategy weights online.
- Baseline mode keeps weights fixed for fair comparison.
- Reporting produces measurable improvement and learning curves.
- Test Lab visualizes routing behavior, success rate, and confusion between routes.
            """.strip()
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("Artifacts")
        st.markdown('<div class="muted">Generated after running the demo pipeline.</div>', unsafe_allow_html=True)
        st.write("")
        st.write("Summary: sovereign_agent/metrics/judge_summary.txt")
        st.write("Strategy history: sovereign_agent/metrics/strategy_history.jsonl")
        st.write("Run log: sovereign_agent/metrics/run_log.jsonl")
        st.write("Plot: sovereign_agent/metrics/strategy_evolution.png")
        st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Chat (add/delete chats + prompt AI)
# -----------------------------
with tab_chat:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Interactive chat")

    if not st.session_state.active_chat_id:
        st.info("Create a chat from the sidebar to begin.")
    else:
        chat = st.session_state.chats[st.session_state.active_chat_id]
        st.markdown(f'<div class="muted">Active chat: {chat["name"]} • Created: {chat["created"]}</div>', unsafe_allow_html=True)
        st.write("")

        # Render chat history
        for msg in chat["messages"]:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        # Input box
        prompt = st.chat_input("Enter your prompt")
        if prompt:
            chat["messages"].append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.write(prompt)

            # Call agent
            response = call_agent(prompt, chat)
            chat["messages"].append({"role": "assistant", "content": response})
            with st.chat_message("assistant"):
                st.write(response)

    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Test Lab (metrics + visualization of test cases)
# -----------------------------
with tab_testlab:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Test Lab")

    st.markdown('<div class="muted">Visualize test cases from run_log.jsonl or upload a custom JSONL file.</div>', unsafe_allow_html=True)
    st.write("")

    uploaded = st.file_uploader("Upload test cases (JSONL)", type=["jsonl"])
    df = None

    if uploaded is not None:
        try:
            lines = uploaded.getvalue().decode("utf-8").splitlines()
            rows = [json.loads(line) for line in lines if line.strip()]
            df = pd.DataFrame(rows)
        except Exception as e:
            st.error(f"Failed to parse uploaded file: {e}")

    else:
        df = run_log_df.copy() if not run_log_df.empty else pd.DataFrame()

    if df is None or df.empty:
        st.info("No test cases available yet. Run the demo pipeline to generate run_log.jsonl.")
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        # Ensure fields exist
        for col in ["expected_route", "chosen_route", "route_correct", "solution_success"]:
            if col not in df.columns:
                df[col] = None

        # KPI row for test lab
        t1, t2, t3 = st.columns(3)
        routing_acc = df["route_correct"].astype(bool).mean() if df["route_correct"].notna().any() else None
        success_rate = df["solution_success"].astype(bool).mean() if df["solution_success"].notna().any() else None
        n = df.shape[0]

        with t1:
            st.markdown(
                f"""
<div class="card">
  <div class="kpi-label">Test cases</div>
  <div class="kpi">{n}</div>
  <div class="muted">Loaded</div>
</div>
""",
                unsafe_allow_html=True,
            )
        with t2:
            st.markdown(
                f"""
<div class="card">
  <div class="kpi-label">Routing accuracy</div>
  <div class="kpi">{("—" if routing_acc is None else f"{routing_acc*100:.1f}%")}</div>
  <div class="muted">Expected vs chosen</div>
</div>
""",
                unsafe_allow_html=True,
            )
        with t3:
            st.markdown(
                f"""
<div class="card">
  <div class="kpi-label">Success rate</div>
  <div class="kpi">{("—" if success_rate is None else f"{success_rate*100:.1f}%")}</div>
  <div class="muted">Task completion</div>
</div>
""",
                unsafe_allow_html=True,
            )

        st.write("")

        # Confusion matrix: expected vs chosen
        if df["expected_route"].notna().any() and df["chosen_route"].notna().any():
            conf = pd.crosstab(df["expected_route"], df["chosen_route"])
            fig = px.imshow(
                conf,
                text_auto=True,
                title="Confusion Matrix (Expected Route vs Chosen Route)",
                aspect="auto",
            )
            fig.update_layout(height=420, margin=dict(l=10, r=10, t=55, b=10))
            st.plotly_chart(fig, use_container_width=True)

        # Trend over time if run_id exists
        if "run_id" in df.columns:
            dft = df.copy()
            dft["route_correct_bool"] = dft["route_correct"].astype(bool)
            dft["solution_success_bool"] = dft["solution_success"].astype(bool)
            dft = dft.sort_values("run_id")

            dft["routing_acc_roll"] = dft["route_correct_bool"].expanding().mean()
            dft["success_roll"] = dft["solution_success_bool"].expanding().mean()

            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(x=dft["run_id"], y=dft["routing_acc_roll"], mode="lines", name="Routing accuracy"))
            fig2.add_trace(go.Scatter(x=dft["run_id"], y=dft["success_roll"], mode="lines", name="Success rate"))
            fig2.update_layout(
                title="Cumulative performance over run_id",
                yaxis=dict(tickformat=".0%"),
                height=420,
                margin=dict(l=10, r=10, t=55, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="white"),
            )
            st.plotly_chart(fig2, use_container_width=True)

        st.write("")
        st.markdown("Test cases table")
        cols = [c for c in ["task_id", "expected_route", "chosen_route", "route_correct", "solution_success", "attempt_number", "context"] if c in df.columns]
        st.dataframe(df[cols] if cols else df, use_container_width=True)

        st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Learning Analytics
# -----------------------------
with tab_learning:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Learning curve")
    if file_exists(PLOT_PATH):
        img = Image.open(PLOT_PATH)
        st.image(img, use_column_width=True)
    else:
        st.info("No plot found yet. Run the demo pipeline to generate strategy_evolution.png")
    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")

    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Interactive weight history")
    if not history_df.empty and "run_id" in history_df.columns:
        melted = history_df.melt(id_vars=["run_id"], var_name="weight", value_name="value")
        fig = px.line(melted, x="run_id", y="value", color="weight", markers=True, title="Strategy weights over time")
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(history_df, use_container_width=True)
    else:
        st.info("No strategy history yet. Run the demo pipeline to generate strategy_history.jsonl")
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Contextual Bandit
# -----------------------------
with tab_context:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Context-specific strategies")
    if isinstance(memory_data, dict) and memory_data:
        global_weights = memory_data.get("weights") or memory_data.get("global") or {}
        contexts = memory_data.get("contexts") if isinstance(memory_data.get("contexts"), dict) else {}

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("Global weights")
            st.json(global_weights) if global_weights else st.info("Global weights not found.")
        with c2:
            st.markdown("Contexts learned")
            st.write(f"{len(contexts)} contexts available") if contexts else st.info("No contexts available yet.")

        if contexts:
            dfc = pd.DataFrame(contexts).T
            st.write("")
            st.markdown("Context weights chart")
            figc = px.bar(
                dfc.reset_index().melt(id_vars="index", var_name="weight", value_name="value"),
                x="index", y="value", color="weight", barmode="group",
                title="Strategy weights by context"
            )
            figc.update_layout(height=460, margin=dict(l=10, r=10, t=55, b=10))
            st.plotly_chart(figc, use_container_width=True)
            st.markdown("Context weights table")
            st.dataframe(dfc, use_container_width=True)
    else:
        st.info("No memory file found. Run the demo pipeline to generate strategy_memory.json")
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Run Logs
# -----------------------------
with tab_logs:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Run logs")
    if summary_text:
        st.code(summary_text, language="text")
    if not run_log_df.empty:
        cols = [c for c in ["task_id", "expected_route", "chosen_route", "route_correct", "solution_success", "attempt_number", "context"] if c in run_log_df.columns]
        st.dataframe(run_log_df[cols] if cols else run_log_df, use_container_width=True)
    else:
        st.info("No run logs found yet. Run the demo pipeline to generate run_log.jsonl.")
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Raw artifacts panel
# -----------------------------
if show_raw_files:
    st.write("")
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("Raw artifacts")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("judge_summary.txt")
        st.code(summary_text, language="text") if summary_text else st.info("Not available yet.")
    with c2:
        st.markdown("strategy_memory.json")
        st.json(memory_data) if memory_data else st.info("Not available yet.")
    st.markdown("</div>", unsafe_allow_html=True)
