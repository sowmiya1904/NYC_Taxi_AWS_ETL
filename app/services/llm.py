# app/services/llm.py
import re
import httpx
from app.config import settings
from app.prompts.sql_generation import build_prompt, build_fix_prompt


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


def _call_ollama(prompt: str) -> str:
    """POST a prompt to Ollama and return the raw response text."""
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
                    "num_predict": 500,
                    "stop": [";"],
                },
            },
            timeout=settings.ollama_timeout,
        )
        response.raise_for_status()
    except httpx.TimeoutException as e:
        raise RuntimeError(f"LLM request timed out after {settings.ollama_timeout}s") from e
    except httpx.HTTPError as e:
        raise RuntimeError(f"LLM request failed: {e}") from e

    return response.json().get("response", "")


def generate_sql(question: str) -> str:
    """Send question to Ollama SQLCoder, return clean SQL string.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    raw = _call_ollama(build_prompt(question))
    return extract_sql(raw, prepend_select=True)


def fix_sql(bad_sql: str, error_msg: str, question: str) -> str:
    """Ask the LLM to correct a SQL query that caused a DB error.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    raw = _call_ollama(build_fix_prompt(bad_sql, error_msg, question))
    return extract_sql(raw, prepend_select=True)
