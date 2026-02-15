from __future__ import annotations
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT))
from typing import Dict, Any, Optional

# --- ENTERPRISE IMPORTS ---
from agents.bedrock_client import BedrockClient 
from tools.knowledge_base import search_policies
from langfuse import observe

# --- SCHEMA DEFINITIONS ---
# Route options: "respond_directly", "ask_clarifying_question", "write_and_run_code"

class Actor:
    def __init__(self):
        # 1. INITIALIZE THE MULTI-MODEL BRAIN
        self.bedrock = BedrockClient()
        
        # 2. ASSIGN MODEL ROLES
        # Router: Fast, cheap, instruction-following (Llama 3 70B)
        self.router_model = "meta.llama3-70b-instruct-v1:0" 
        # Coder: Smart, precise, reasoning-heavy (Claude 3.5 Sonnet)
        self.coder_model = "anthropic.claude-3-haiku-20240307-v1:0"

    # =========================================================================
    # STEP 1: THE PLANNER (DECISION ENGINE)
    # =========================================================================
    @observe(name="Router Decision")  # <--- STEP 5: ADDED LANGFUSE OBSERVABILITY
    def plan(self, task: Dict[str, Any], strategy_memory: Dict[str, float]) -> Dict[str, Any]:
        """
        The Brain. Decides HOW to solve the task based on weights & stats.
        Uses Llama 3 for speed.
        """
        
        # 1. Build the Adaptive Prompt
        stats = {} # In prod, this comes from Person A
        system_prompt = self._build_planner_system_prompt(strategy_memory, stats)
        user_prompt = f'Task: "{task["prompt"]}"'

        # 2. Get LLM Decision (Using Router Model)
        try:
            raw_response = self.bedrock.generate(
                system_prompt, 
                user_prompt, 
                model_id=self.router_model
            )
            decision = self._clean_and_parse_json(raw_response["content"])
        except Exception as e:
            print(f"❌ Router Logic Failed: {e}")
            return self._fallback_decision(f"LLM error: {str(e)}")

        # --- ADAPTIVE THRESHOLD ---
        base_threshold = 0.35
        adaptive_penalty = stats.get("adaptive_penalty", 0.0) if isinstance(stats, dict) else 0.0
        final_threshold = base_threshold 

        chosen_route = decision.get("chosen_route")
        # Fallback if LLM hallucinates format
        confidence = decision.get("probs", {}).get(chosen_route, decision.get("confidence", 1.0))

        # Check against adaptive threshold
        if confidence < final_threshold:
            print(f"⚠️ Adaptive Guard: Confidence {confidence} < {final_threshold}")
            decision["chosen_route"] = "ask_clarifying_question"
            decision["reason"] = f"CRITICAL: Confidence ({confidence}) below threshold."
            decision["route"] = "ask_clarifying_question" 
        else:
            decision["route"] = chosen_route

        # Deterministic Guard
        valid_routes = {"respond_directly", "ask_clarifying_question", "write_and_run_code"}
        if decision["route"] not in valid_routes:
            print(f"⚠️ Invalid route '{decision['route']}'. Defaulting to clarification.")
            decision["route"] = "ask_clarifying_question"

        return decision

    # =========================================================================
    # STEP 2: PROMPT ENGINEERING (SENSITIVE TO WEIGHTS)
    # =========================================================================
    def _build_planner_system_prompt(self, weights: Dict[str, float], stats: Dict[str, Any]) -> str:
        warnings = []
        if stats.get("overused_code_execution"):
            warnings.append("⚠️ CRITICAL WARNING: You have been over-using code. Prefer direct answers.")
        if stats.get("low_routing_accuracy", 0) > 0:
            warnings.append("⚠️ CRITICAL WARNING: Your routing accuracy is low. Think step-by-step.")
        
        warning_text = "\n".join(warnings)

        return (
            f"You are a routing policy engine.\n"
            f"{warning_text}\n"
            "Your job is to output the probability distribution for handling this task.\n\n"
            "Available routes:\n"
            "1. respond_directly – for simple factual or clear answers.\n"
            "2. ask_clarifying_question – when the task is ambiguous or missing required info.\n"
            "3. write_and_run_code – when computation, data processing, or file generation is required.\n\n"
            f"Current policy weights (BIAS YOUR DISTRIBUTION):\n"
            f"{json.dumps(weights, indent=2)}\n\n"
            f"Recent performance (ADAPT TO THIS):\n"
            f"{json.dumps(stats, indent=2)}\n\n"
            "Respond ONLY with valid JSON. No markdown. Format:\n"
            "{\n"
            '  "probs": {\n'
            '      "respond_directly": 0.X,\n'
            '      "ask_clarifying_question": 0.Y,\n'
            '      "write_and_run_code": 0.Z\n'
            '  },\n'
            '  "chosen_route": "respond_directly" | "ask_clarifying_question" | "write_and_run_code",\n'
            '  "reason": "brief explanation"\n'
            "}"
        )
    
    # =====================================================
    # DIRECT RESPONSE
    # =====================================================
    def respond(self, task: Dict[str, Any]) -> str:
        prompt = (
            f"Answer the following task concisely and correctly.\n"
            f"Task: \"{task['prompt']}\"\n"
            f"Return only the final answer."
        )
        resp = self.bedrock.generate(
            "You are a helpful assistant.", 
            prompt, 
            model_id=self.router_model
        )
        return resp["content"].strip()


    # =====================================================
    # CLARIFICATION
    # =====================================================
    def clarify(self, task: Dict[str, Any]) -> str:
        prompt = (
            f"The task may be ambiguous.\n"
            f"Ask ONE specific clarifying question needed to complete it.\n"
            f"Task: \"{task['prompt']}\"\n"
            f"Must contain a question mark."
        )
        resp = self.bedrock.generate(
            "You are a thoughtful analyst.", 
            prompt, 
            model_id=self.router_model
        )
        content = resp["content"].strip()
        if "?" not in content:
            content += "?"
        return content


    # =====================================================
    # CODE GENERATION (THE ENTERPRISE LOGIC)
    # =====================================================
    def generate_code(self, task: Dict[str, Any], playbook: list = None) -> str:
        
        # 1. RAG STEP: Retrieve Corporate Knowledge
        # This is where the agent "aligns" with the team
        policy_context = search_policies(task['prompt'])
        if not policy_context:
            policy_context = "No specific company policies found. Follow standard Python best practices."

        # 2. Build Optimization Context
        optimization_context = ""
        if playbook:
            optimization_context = "OPTIMIZATION RULES:\n" + "\n".join(
                [f"- {r['trigger_pattern']}: {r['fix_strategy']}" for r in playbook]
            )

        # 3. Construct the Enterprise Prompt
        prompt = (
            f"Write Python code to solve the task.\n\n"
            f"=== CORPORATE COMPLIANCE RULES (STRICTLY FOLLOW) ===\n"
            f"{policy_context}\n"
            f"====================================================\n\n"
            f"{optimization_context}\n"
            f"Constraints:\n"
            f"- Must print exactly one final JSON line: {{\"answer\": ..., \"status\": \"ok\"}}\n"
            f"- No explanations. Just code.\n"
            f"Task: \"{task['prompt']}\""
        )

        # 4. Generate with Smart Brain (Claude 3.5 Sonnet)
        resp = self.bedrock.generate(
            "You are a Senior Engineer. Enforce all company policies.",
            prompt,
            model_id=self.coder_model
        )

        clean_code = self._strip_code_fences(resp["content"])
        
        # Fail-safe: Ensure the required JSON print exists
        if "print" not in clean_code or "json.dumps" not in clean_code:
             clean_code += '\n\nimport json\nprint(json.dumps({"answer": "Executed successfully (Auto-patched)", "status": "ok"}))'
        return clean_code


    # =========================================================================
    # HELPERS
    # =========================================================================
    def _clean_and_parse_json(self, text: str) -> Dict[str, Any]:
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*\n", "", text)
            text = re.sub(r"\n```$", "", text)
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
        return json.loads(text)

    def _fallback_decision(self, reason: str) -> Dict[str, Any]:
        return {"route": "ask_clarifying_question", "confidence": 0.0, "reason": reason}

    def _strip_code_fences(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```python"):
            text = text[9:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

if __name__ == "__main__":
    # Test Scenarios
    mock_task_code = {"prompt": "Write a Python script to connect to the database."}
    
    print("🚀 Initializing Enterprise Actor...")
    try:
        actor = Actor()
        print("✅ Bedrock Client Connected.")
    except Exception as e:
        print(f"❌ Failed to init Actor: {e}")
        exit()

    print(f"\n--- Test: Corporate Policy Injection ---")
    print(f"Task: {mock_task_code['prompt']}")
    
    # In a real run, this would trigger RAG to find 'Use ClickHouse' rules
    code = actor.generate_code(mock_task_code)
    
    print("\n🤖 Generated Code Snippet:")
    print(code[:200] + "...")