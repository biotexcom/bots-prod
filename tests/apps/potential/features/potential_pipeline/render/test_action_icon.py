"""ActionIcon registry — one icon source for the potential domain (design §4.4)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon


def test_action_icon_values() -> None:
    assert ActionIcon.PERIOD.value == "🌙"
    assert ActionIcon.COKE.value == "💊"
    assert ActionIcon.ANALYSES.value == "🧪"
    assert ActionIcon.DOCTOR_1ST.value == "🥼"
    assert ActionIcon.TREATMENT.value == "🤒"
    assert ActionIcon.DOCTOR_2ND.value == "🥼🥼"
    assert ActionIcon.OTHER.value == "🔖"
    assert ActionIcon.DIF.value == "💉"
    assert ActionIcon.FLIGHT.value == "✈️"


def test_doctor_2nd_is_two_doctor_1st_glyphs() -> None:
    # guards the icon-sweep trap: 🥼 ⊂ 🥼🥼
    assert ActionIcon.DOCTOR_2ND.value == ActionIcon.DOCTOR_1ST.value * 2
