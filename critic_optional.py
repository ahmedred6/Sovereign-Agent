import boto3
import json
import os
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(dotenv_path=".env") 

class BedrockClient:
    def __init__(self, region_name=None):
        # Allow override, otherwise use env var, otherwise default to us-east-1
        self.region = region_name or os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        
        # Boto3 automatically picks up AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY from env
        try:
            self.client = boto3.client("bedrock-runtime", region_name=self.region)
        except Exception as e:
            print(f"❌ Critical Error: Could not connect to AWS Bedrock. Check .env credentials. Error: {e}")
            self.client = None

    def generate(self, system_prompt: str, user_prompt: str, model_id: str) -> Dict[str, Any]:
        """
        Unified generation method that handles formatting for both Claude and Llama 3.
        """
        if not self.client:
            return {"content": "Error: Bedrock client not connected.", "model": model_id}

        try:
            if "claude" in model_id:
                return self._invoke_claude(system_prompt, user_prompt, model_id)
            elif "llama" in model_id:
                return self._invoke_llama(system_prompt, user_prompt, model_id)
            else:
                raise ValueError(f"Unsupported model: {model_id}")
        except Exception as e:
            print(f"❌ Bedrock Invocation Error ({model_id}): {e}")
            # Fallback mock response so demo doesn't crash if AWS keys fail
            return {"content": f"Error calling model: {e}", "model": model_id}

    def _invoke_claude(self, system_prompt, user_prompt, model_id):
        # Claude 3 Messages API Format
        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
            "temperature": 0.1
        })
        response = self.client.invoke_model(body=body, modelId=model_id)
        response_body = json.loads(response.get("body").read())
        return {"content": response_body["content"][0]["text"], "model": model_id}

    def _invoke_llama(self, system_prompt, user_prompt, model_id):
        # Llama 3 Instruct Format
        prompt = f"""
        <|begin_of_text|><|start_header_id|>system<|end_header_id|>
        {system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>
        {user_prompt}<|eot_id|><|start_header_id|>assistant<|end_header_id|>
        """
        body = json.dumps({
            "prompt": prompt,
            "max_gen_len": 512,
            "temperature": 0.1,
            "top_p": 0.9
        })
        response = self.client.invoke_model(body=body, modelId=model_id)
        response_body = json.loads(response.get("body").read())
        return {"content": response_body["generation"], "model": model_id}