"""Unit tests for _normalize_payload — guards the report against the 6 legacy
double-encoded contact_reassigned payloads (real prod data, found 2026-06-15)."""

from __future__ import annotations

from apps.potential.repositories.candidate_events_repo import _normalize_payload


def test_dict_passes_through() -> None:
    p = {"to_manager_name": "Zaynab"}
    assert _normalize_payload(p) is p


def test_double_encoded_string_is_recovered() -> None:
    # asyncpg decodes a jsonb STRING value to a Python str holding JSON.
    raw = '{"to_manager_id": 8778530878, "to_manager_name": "Zaynab"}'
    assert _normalize_payload(raw) == {
        "to_manager_id": 8778530878,
        "to_manager_name": "Zaynab",
    }


def test_unparseable_string_becomes_empty() -> None:
    assert _normalize_payload("not json at all") == {}


def test_non_object_json_becomes_empty() -> None:
    # A JSON array / scalar is not a payload object.
    assert _normalize_payload("[1, 2, 3]") == {}
    assert _normalize_payload("42") == {}


def test_none_becomes_empty() -> None:
    assert _normalize_payload(None) == {}
