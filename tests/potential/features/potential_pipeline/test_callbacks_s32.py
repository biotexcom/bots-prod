"""S32: AnalysesMenuSub callback + CardAction.ANALYSES_MENU."""

from potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
    CardAction,
)


def test_card_action_analyses_menu_exists():
    assert CardAction.ANALYSES_MENU == "analyses_menu"


def test_analyses_menu_actions():
    assert AnalysesMenuAction.ANALYSES == "analyses"
    assert AnalysesMenuAction.DOCTOR_1ST == "doctor_1st"
    assert AnalysesMenuAction.TREATMENT == "treatment"
    assert AnalysesMenuAction.DOCTOR_2ND == "doctor_2nd"
    assert AnalysesMenuAction.BACK == "back"


def test_analyses_menu_sub_pack_length():
    cb = AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND)
    packed = cb.pack()
    assert len(packed.encode("utf-8")) <= 64
