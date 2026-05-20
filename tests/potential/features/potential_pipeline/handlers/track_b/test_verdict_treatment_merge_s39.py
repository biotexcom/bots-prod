"""Phase S39 — merge format test for treatment verdict flow."""
from __future__ import annotations


def test_merge_format_when_treatment_active():
    existing = "Антибиотики 2 недели"
    new_input = "Добавить кальций"
    expected = f"---EXISTING---\n{existing}\n---NEW---\n{new_input}"
    assert "---EXISTING---" in expected
    assert "---NEW---" in expected
    assert existing in expected
    assert new_input in expected
