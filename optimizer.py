from openai import OpenAI
import os
from dotenv import load_dotenv
load_dotenv(dotenv_path=".env")


class LLMClient:
    def __init__(self, model="gpt-4o-mini", temperature=0.2):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model
        self.temperature = temperature

    def generate(self, system_prompt: str, user_prompt: str):
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        ) 

        content = response.choices[0].message.content
        usage = response.usage
        print("\n===== RAW LLM OUTPUT =====")
        print(content)
        print("===== END OUTPUT =====\n")
        return {
            "content": content,
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
            "total_tokens": usage.total_tokens if usage else None
        }
