"""The Saturday works leg — the digest renderer and the ingest verbs."""

from __future__ import annotations

from tooling.selfheal.engine import works as works_mod


def test_retro_digest_holds_100_rows_before_truncating() -> None:
    """The digest cap fits a full deduped proposal shelf (owner ask 2026-07-25)."""

    def _rows(n: int) -> list[dict[str, object]]:
        return [
            {"id": i, "repair_class": "x", "red_evidence": f"e{i}"} for i in range(n)
        ]

    full = works_mod.build_retro_digest(_rows(100), [])  # type: ignore[arg-type]
    assert "more rows" not in full
    assert "e99" in full

    truncated = works_mod.build_retro_digest(_rows(120), [])  # type: ignore[arg-type]
    assert "... and 20 more rows" in truncated
