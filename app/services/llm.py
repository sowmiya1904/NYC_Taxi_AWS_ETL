# app/services/llm.py
import re
import httpx
from app.config import settings
from app.prompts.sql_generation import build_prompt, build_fix_prompt, CANNED_QUERIES

# Known valid tables; used by sanitize_sql to fix LLM typos/hallucinations.
_VALID_TABLES = {
    "agg_daily_kpis",
    "dim_date",
    "agg_hourly_demand",
    "agg_vendor_daily",
    "agg_zone_demand",
}

# Common LLM table-name mistakes → correct name.
_TABLE_TYPOS = {
    "agg_daily_kips":      "agg_daily_kpis",
    "agg_daily_kpi":       "agg_daily_kpis",
    "agg_hourly_demands":  "agg_hourly_demand",
    "agg_vendor_dailys":   "agg_vendor_daily",
    "vendor_info":         "agg_vendor_daily",
    "vendor_daily":        "agg_vendor_daily",
    "zone_demand":         "agg_zone_demand",
    "hourly_demand":       "agg_hourly_demand",
}


def sanitize_sql(sql: str) -> str:
    """Fix common SQLCoder:7b generation mistakes before execution."""
    # Fix missing space: FROMword → FROM word, JOINword → JOIN word, etc.
    sql = re.sub(r'\b(FROM|JOIN|INTO|UPDATE|TABLE)\s*(?=\w)', r'\1 ', sql, flags=re.IGNORECASE)

    # Fix known table-name typos
    for wrong, right in _TABLE_TYPOS.items():
        sql = re.sub(rf'\b{re.escape(wrong)}\b', right, sql, flags=re.IGNORECASE)

    return sql.strip()


def extract_sql(text: str, prepend_select: bool = False) -> str:
    """Clean LLM output to a bare SQL string."""
    # Strip markdown code fences
    match = re.search(r"```(?:sql)?\s*\n?(.*?)(?:\n```|$)", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1).strip()

    # If text starts with SELECT already, return as-is
    if re.match(r"^\s*SELECT", text, re.IGNORECASE):
        return sanitize_sql(text)

    # SQLCoder prompt ends with "SELECT" — model returns the rest
    if prepend_select:
        return sanitize_sql(f"SELECT {text.strip()}")

    # Last resort: find SELECT anywhere in the text
    sel = re.search(r"(SELECT\s.+)", text, re.DOTALL | re.IGNORECASE)
    if sel:
        return sanitize_sql(sel.group(1).strip())

    return sanitize_sql(text.strip())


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
    """Return SQL for the user question.

    Checks canned queries first (exact sidebar questions) so the 6 known
    examples always produce correct SQL without touching the LLM.
    Falls back to Ollama for arbitrary questions.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    key = question.strip().lower()
    if key in CANNED_QUERIES:
        return CANNED_QUERIES[key]

    raw = _call_ollama(build_prompt(question))
    return extract_sql(raw, prepend_select=True)


def fix_sql(bad_sql: str, error_msg: str, question: str) -> str:
    """Ask the LLM to correct a SQL query that caused a DB error.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    raw = _call_ollama(build_fix_prompt(bad_sql, error_msg, question))
    return extract_sql(raw, prepend_select=True)
