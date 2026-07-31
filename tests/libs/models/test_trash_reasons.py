"""The pipeline-side trash reason (LOCKED §21) is declared, not a bare literal."""

from __future__ import annotations

from pathlib import Path

from libs.models.trash_reasons import PipelineTrashReason

_ARCHIVE_SERVICE = (
    Path(__file__).resolve().parents[3] / "apps/potential/services/archive_service.py"
)


def test_archived_by_manager_is_the_persisted_string() -> None:
    # 9 production rows already carry this exact value — the enum must not
    # change what is written, only give it a name.
    assert PipelineTrashReason.ARCHIVED_BY_MANAGER.value == "archived_by_manager"


def test_archive_service_writes_the_enum_value() -> None:
    src = _ARCHIVE_SERVICE.read_text(encoding="utf-8")
    assert "PipelineTrashReason.ARCHIVED_BY_MANAGER" in src
    assert 'reason="archived_by_manager"' not in src
