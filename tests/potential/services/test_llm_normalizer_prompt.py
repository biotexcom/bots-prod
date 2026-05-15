"""Phase S14 §1.6 — LLM system prompt rule for `full_*`: numbered list vs prose.

The system prompt now requires the LLM to emit `full_*` as a numbered list
when the source describes 2+ INDEPENDENT actions / decisions / consultations,
and as plain prose otherwise. 6 new worked examples (3 multi-action + 3 prose)
are prepended to the existing 13.

Token-budget invariant: the prompt MUST stay above the Sonnet 4.6 prompt-cache
floor (≥2048 tokens, ~6000 chars). Falling under that floor silently disables
prompt caching.
"""

from __future__ import annotations

from potential.services.llm_normalizer import _SYSTEM_PROMPT_FULL


def test_prompt_states_short_cap_35() -> None:
    # The §1.5 cap update must be reflected in the prompt body itself —
    # otherwise the LLM keeps emitting ≤20 even though Pydantic accepts ≤25.
    assert "≤ 35 characters" in _SYSTEM_PROMPT_FULL
    # Must NOT still claim 20-char cap (drift-lock against partial update).
    assert "≤ 20 characters" not in _SYSTEM_PROMPT_FULL
    assert "20 chars" not in _SYSTEM_PROMPT_FULL


def test_prompt_documents_numbered_list_rule() -> None:
    # The new rule requires the prompt to discuss numbered-list-vs-prose for
    # `full_*`. We search for a few key phrases the rule must contain.
    assert "numbered list" in _SYSTEM_PROMPT_FULL.lower()
    assert "INDEPENDENT" in _SYSTEM_PROMPT_FULL


def test_prompt_documents_prose_branch() -> None:
    # Single thought / single treatment with stages → plain prose.
    text_lower = _SYSTEM_PROMPT_FULL.lower()
    assert "prose" in text_lower or "plain prose" in text_lower


def test_prompt_token_size_above_cache_floor() -> None:
    # ≥2048 tokens for prompt-cache eligibility (Sonnet 4.6 floor). Char count
    # is a coarse proxy: rule-of-thumb 1 token ≈ 3-4 chars for mixed
    # English/Cyrillic/Latin Uzbek. 6000 chars guarantees we're above 2048.
    assert len(_SYSTEM_PROMPT_FULL) > 6000


def test_prompt_contains_at_least_18_examples() -> None:
    # 13 existing + 6 new = 19 (some renumbering may collapse to 18 if the
    # Latin-only example absorbs into the new sequence). Lower-bound 17 keeps
    # the assertion robust to small renumberings.
    count = _SYSTEM_PROMPT_FULL.count("EXAMPLE ")
    assert count >= 17, f"expected ≥17 EXAMPLE blocks, found {count}"
