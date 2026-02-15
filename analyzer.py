import re


def extract_python_code(text: str) -> str:
    """
    Extract first Python function block from LLM output.
    Removes markdown fences and explanations.
    """

    if not text:
        return ""

    # Remove markdown code fences
    text = re.sub(r"```python", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```", "", text)

    # Try to extract first function definition
    match = re.search(r"(def\s+\w+\s*\(.*?\):[\s\S]*)", text)
    if match:
        return match.group(1).strip()

    # Fallback: return original stripped text
    return text.strip()