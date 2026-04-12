# app/services/llm.py
import re
import httpx
from app.config import settings
from app.prompts.sql_generation import build_prompt

def extract_sql(text: str, prepend_select: bool = False) -> str:
    """Clean LLM output to a bare SQL string."""
    # Strip markdown code fences
    match = re.search(r"```(?:sql)?\s*\n?(.*?)(?:\n```|$)", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1).strip()

    # If text starts with SELECT already, return as-is
    if re.match(r"^\s*SELECT", text, re.IGNORECASE):
        return text.strip()

    # SQLCoder prompt ends with "SELECT" — model returns the rest
    if prepend_select:
        return f"SELECT {text.strip()}"

    # Last resort: find SELECT anywhere in the text
    sel = re.search(r"(SELECT\s.+)", text, re.DOTALL | re.IGNORECASE)
    if sel:
        return sel.group(1).strip()

    return text.strip()

def generate_sql(question: str) -> str:
    """Send question to Ollama SQLCoder, return clean SQL string.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    prompt = build_prompt(question)
    try:
        response = httpx.post(
            f"{settings.ollama_url}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "num_predict": 300,
                    "stop": [";", "\n\n"],
                },
            },
            timeout=settings.ollama_timeout,
        )
        response.raise_for_status()
    except httpx.TimeoutException as e:
        raise RuntimeError(f"LLM request timed out after {settings.ollama_timeout}s") from e
    except httpx.HTTPError as e:
        raise RuntimeError(f"LLM request failed: {e}") from e

    raw = response.json().get("response", "")
    return extract_sql(raw, prepend_select=True)
