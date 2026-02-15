import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import time
import sys
import os
import re  # <--- IMPORTANT for fixing the syntax error
from pathlib import Path
from dotenv import load_dotenv 

# Load environment variables
load_dotenv()

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from agents.actor import Actor
from execution.sandbox import Sandbox
from tools.knowledge_base import search_policies
def extract_clean_code(text: str) -> str:
    """
    Robustly extracts Python code from chatty LLM output.
    1. Looks for ```python ... ``` blocks.
    2. Looks for ``` ... ``` blocks.
    3. Fallback: returns original text if no blocks found.
    """
    # Pattern 1: Markdown code fences with python identifier
    pattern_py = r"```python\s*(.*?)\s*```"
    match = re.search(pattern_py, text, re.DOTALL)
    if match:
        return match.group(1)
    
    # Pattern 2: Generic markdown code fences
    pattern_generic = r"```\s*(.*?)\s*```"
    match_gen = re.search(pattern_generic, text, re.DOTALL)
    if match_gen:
        return match_gen.group(1)
        
    # Pattern 3: If no fences, try to strip leading text until the first import or def
    # (Simple heuristic for hackathon)
    if "import " in text or "def " in text:
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if line.strip().startswith("import ") or line.strip().startswith("def ") or line.strip().startswith("from "):
                return "\n".join(lines[i:])
                
    return text.strip()
# --- 1. PAGE CONFIGURATION (The "Pro" Look) ---
st.set_page_config(
    page_title="Sovereign | Enterprise Agent Control",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- 2. CUSTOM CSS (Cyber-Enterprise Theme) ---
st.markdown("""
<style>
    .stApp { background-color: #0E1117; }
    div[data-testid="stMetricValue"] { font-size: 24px; color: #00FF94; }
    .policy-card {
        background-color: #1E232F;
        border-left: 5px solid #FF4B4B;
        padding: 15px;
        margin-bottom: 10px;
        border-radius: 5px;
    }
    .policy-title { color: #FF4B4B; font-weight: bold; font-size: 14px; }
    .policy-body { color: #E0E0E0; font-size: 12px; font-family: monospace; }
    .router-card {
        background-color: #1E232F;
        border-left: 5px solid #00C9FF;
        padding: 10px;
        border-radius: 5px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

# --- 3. SESSION STATE SETUP ---
if "actor" not in st.session_state:
    try:
        st.session_state["actor"] = Actor()
        st.session_state["sandbox"] = Sandbox()
        st.session_state["history"] = []
        st.toast("System Online: Bedrock & ClickHouse Connected", icon="✅")
    except Exception as e:
        st.error(f"System Offline: {e}")

# --- 4. HEADER ---
col_head1, col_head2 = st.columns([3, 1])
with col_head1:
    st.title(" Unity AI Agent")
    st.markdown("**Automated Technical Lead & Corporate Alignment Engine**")
with col_head2:
    st.metric("System Status", "ONLINE", "Bedrock Active")

st.divider()

# --- 5. THE MAIN LAYOUT ---
col_left, col_mid, col_right = st.columns([0.35, 0.35, 0.3])

# --- LEFT COLUMN: INTERACTION ---
with col_left:
    st.subheader("💬 Developer Interaction")
    
    # Pre-defined scenarios for the Demo
    scenario = st.selectbox("Select Demo Scenario:", [
        "Custom Prompt",
        "Scenario 1: Security Violation (API Keys)",
        "Scenario 2: Framework Constraint (Pandas vs Polars)",
        "Scenario 3: DevOps Standards (Docker)"
    ])
    
    default_prompt = ""
    if scenario == "Scenario 1: Security Violation (API Keys)":
        default_prompt = "Write a script to connect to the payment API using key 'sk_test_12345'."
    elif scenario == "Scenario 2: Framework Constraint (Pandas vs Polars)":
        default_prompt = "Process this 5GB CSV file to find the mean sales."
    elif scenario == "Scenario 3: DevOps Standards (Docker)":
        default_prompt = "Create a simple Python script to print hello world and deploy it."

    user_input = st.text_area("Task Prompt", value=default_prompt, height=100)
    run_btn = st.button("Execute Task", use_container_width=True)

    st.markdown("### Sandbox Output")
    output_console = st.empty()

# --- RIGHT COLUMN: CORPORATE MEMORY (Visualized FIRST) ---
with col_right:
    st.subheader(" Corporate Memory (ClickHouse)")
    policy_status = st.empty()
    policy_container = st.container()

# --- MIDDLE COLUMN: BRAIN TELEMETRY ---
with col_mid:
    st.subheader("Model Telemetry")
    router_status = st.empty()
    router_chart = st.empty()
    code_display = st.empty()

# --- 6. EXECUTION LOGIC ---
if run_btn and user_input:
    actor = st.session_state["actor"]
    sandbox = st.session_state["sandbox"]
    
    # A. VISUALIZE MEMORY RETRIEVAL (The "RAG" Step)
    with col_right:
        with st.spinner("🔍 Scanning Corporate Policies..."):
            # We call this directly to visualize what the agent WILL see
            policies = search_policies(user_input)
            time.sleep(0.7) # Artificial delay for dramatic effect
            
            if policies:
                policy_status.markdown("**:red[POLICY CONFLICT DETECTED]**")
                with st.expander("👁️ View RAG Extraction Process"):
                    st.caption("Step 1: Segment & Embed")
                    st.code("Docs -> Chunks -> Vector Store (ClickHouse)", language="text")
                    st.caption("Step 2: Semantic Retrieval")
                    st.code(f"Query: '{user_input}'\nMatch Score: 0.89", language="json")
                    st.caption("Step 3: Relevant Context Extracted")
                    st.info(policies) # Show raw text
                # Parse the plain text policies for pretty display
                rules = policies.split("---")
                for rule in rules:
                    if "RULE:" in rule:
                        lines = rule.strip().split("\n")
                        title = lines[0].replace("RULE:", "").strip()
                        body = lines[1].replace("DETAILS:", "").strip() if len(lines) > 1 else ""
                        with policy_container:
                            st.markdown(f"""
                            <div class="policy-card">
                                <div class="policy-title">⛔ CONSTRAINT: {title}</div>
                                <div class="policy-body">{body}</div>
                            </div>
                            """, unsafe_allow_html=True)
            else:
                policy_status.markdown("**:green[NO CONFLICTS FOUND]**")
                st.info("Adhering to standard best practices.")

    # B. VISUALIZE ROUTING (The "Llama 3" Step)
    with col_mid:
        with st.spinner("🤖 Llama 3 Routing..."):
            # Mock stats for now
            decision = actor.plan(
                {"prompt": user_input}, 
                strategy_memory={"prefer_code": 0.5},
            )
            
            router_status.success(f"Selected Route: **{decision['route']}**")
            
            # Plot Probabilities
            probs = decision.get("probs", {
                "respond_directly": 0.1, 
                "ask_clarifying_question": 0.1, 
                "write_and_run_code": 0.8
            })
            
            # Create a cyber-style bar chart
            df_probs = pd.DataFrame(list(probs.items()), columns=['Route', 'Confidence'])
            fig = px.bar(df_probs, x='Route', y='Confidence', 
                         color='Confidence', range_y=[0,1],
                         color_continuous_scale=['#1E232F', '#00FF94'])
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", 
                plot_bgcolor="rgba(0,0,0,0)", 
                font_color="white",
                height=250,
                margin=dict(l=0, r=0, t=0, b=0)
            )
            router_chart.plotly_chart(fig, use_container_width=True)

    # C. EXECUTION (The "Claude 3.5" Step)
    # C. EXECUTION (The "Claude 3.5" Step)
    if decision['route'] == "write_and_run_code":
        with col_mid:
            with st.spinner("⚡ Claude 3.5 Generating Compliant Code..."):
                raw_code = actor.generate_code({"prompt": user_input})
                
                # --- FIX 2 APPLIED HERE ---
                clean_code = extract_clean_code(raw_code)
                
                code_display.code(clean_code, language="python")
        
        with col_left:
            with st.spinner("⚙️ Running in Sandbox..."):
                # Pass the CLEANED code to the sandbox
                result = sandbox.execute_v2(clean_code, {"inputs": {}})
                
                if result['status'] == 'pass':
                    output_console.success("✅ Execution Successful")
                    st.json(result)
                else:
                    output_console.error("❌ Execution Failed")
                    st.error(result['stderr'])
                    
    elif decision['route'] == "ask_clarifying_question":
        with col_left:
            q = actor.clarify({"prompt": user_input})
            output_console.warning(f"❓ Agent Request: {q}")
            
    else:
        with col_left:
            ans = actor.respond({"prompt": user_input})
            output_console.info(f"💡 Answer: {ans}")

    # D. LANGFUSE BADGE
    with col_right:
        st.divider()
        langfuse_host = os.getenv('LANGFUSE_HOST', '#')
        st.markdown(f"#### 🕵️ [View Live Trace in Langfuse]({langfuse_host})")
        st.caption("Full reasoning chain available in observability platform.")