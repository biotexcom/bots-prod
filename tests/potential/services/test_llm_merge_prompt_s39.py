"""Phase S39 — LLM merge mode rule in system prompt."""
from potential.services.llm_normalizer import _SYSTEM_PROMPT_FULL


def test_merge_mode_rule_in_prompt():
    assert "MERGE MODE" in _SYSTEM_PROMPT_FULL
    assert "---EXISTING---" in _SYSTEM_PROMPT_FULL
    assert "---NEW---" in _SYSTEM_PROMPT_FULL
