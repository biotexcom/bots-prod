"""Phase S18a — full name display for list view (no abbreviation)."""

from __future__ import annotations

from libs.core.i18n import _t


def format_list_name(raw: str | None) -> str:
    if not raw or not raw.strip():
        return _t(ru="без имени", uz="ismsiz")
    return raw.strip()
