from app.prompts.sql_generation import build_prompt


def test_prompt_contains_table_names():
    prompt = build_prompt("How many trips per day?")
    assert "agg_daily_kpis" in prompt
    assert "agg_hourly_demand" in prompt
    assert "agg_zone_demand" in prompt


def test_prompt_contains_question():
    question = "What is the busiest hour on weekdays?"
    prompt = build_prompt(question)
    assert question in prompt


def test_prompt_ends_with_sql_cue():
    prompt = build_prompt("test question")
    assert prompt.strip().endswith("SELECT") or "SELECT" in prompt[-50:]
