"""build_lab_registry — empty when unbound, one row when a group is set."""

from libs.config import LabBindingConfig, Settings
from lab.config import build_lab_registry


def _settings(settings: Settings, **lab) -> Settings:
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
