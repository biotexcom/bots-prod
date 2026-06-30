"""S32: AnalysesMenuSub callback + CardAction.ANALYSES_MENU."""

from apps.potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
    CardAction,
)


def test_card_action_analyses_menu_exists() -> None:
    assert CardAction.ANALYSES_MENU.value == "analyses_menu"


def test_analyses_menu_actions() -> None:
    assert AnalysesMenuAction.ANALYSES.value == "analyses"
    assert AnalysesMenuAction.DOCTOR_1ST.value == "doctor_1st"
    assert AnalysesMenuAction.TREATMENT.value == "treatment"
    assert AnalysesMenuAction.DOCTOR_2ND.value == "doctor_2nd"
    assert AnalysesMenuAction.BACK.value == "back"


def test_analyses_menu_sub_pack_length() -> None:
    cb = AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND)
    packed = cb.pack()
    assert len(packed.encode("utf-8")) <= 64
