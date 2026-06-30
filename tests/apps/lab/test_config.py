"""build_lab_registry — empty when unbound, one row when a group is set."""

from typing import Any

import pytest

from apps.lab.config import build_lab_registry
from libs.core.config import LabBindingConfig, Settings


def _settings(settings: Settings, **lab: Any) -> Settings:
    return settings.model_copy(update={"lab": LabBindingConfig(**lab)})


def test_empty_when_group_id_zero(settings: Settings) -> None:
    assert build_lab_registry(_settings(settings)) == {}


def test_one_row_when_group_set(settings: Settings) -> None:
    reg = build_lab_registry(
        _settings(
            settings,
            lab_id=7,
            name="Lab",
            group_id=-1001234567890,
            board_topic_id=2,
            panel="surrogate",
        )
    )
    assert set(reg) == {7}
    assert reg[7].group_id == -1001234567890
    assert reg[7].board_topic_id == 2


def test_partial_binding_fails_fast(settings: Settings) -> None:
    # group set but board_topic_id left 0 → must raise at boot, never run with a
    # zero board topic that would post into the General topic.
    with pytest.raises(ValueError, match="partial"):
        build_lab_registry(
            _settings(settings, lab_id=7, group_id=-1001234567890, board_topic_id=0)
        )
