"""Phase S14 §7.6 + Rule 14 — universal header builders.

`build_main_card_header(card, *, coke_cycle, program_type)` returns the
7-line block at the top of the main card; every line auto-hides when
data is empty. `build_subcard_header(card, *, coke_cycle, program_type)`
returns the 3-line slim variant for sub-cards (Rule 14).

Both consume `PotentialCardData` and pull the trainee's primary phone +
its `telegram_username` field internally. `coke_cycle` is the optional
header counter computed by `compute_last_coke_cycle` (Task 2.4).
`program_type` is None until S15 wires it in.
"""

from __future__ import annotations

from datetime import datetime, timezone

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.enums import BloodType, City, ContactStatus
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.header import (
    build_main_card_header,
    build_subcard_header,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _contact(
    *,
    name: str = "Маша Иванова",
    age: int | None = 28,
    city: City | None = City.TASHKENT,
    height: int | None = 165,
    weight: int | None = 60,
    blood_type: BloodType | None = BloodType.III_POS,
    cesarean_count: int | None = 2,
    children_count: int | None = 1,
) -> Contact:
    return Contact(
        id=1,
        name=name,
        age=age,
        city=city,
        height=height,
        weight=weight,
        blood_type=blood_type,
        cesarean_count=cesarean_count,
        children_count=children_count,
        status=ContactStatus.HOT,
        created_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )


def _phone(
    *,
    is_primary: bool = True,
    has_whatsapp: bool = True,
    has_telegram: bool = True,
    telegram_username: str | None = "masha_ivanova",
) -> ContactPhone:
    return ContactPhone(
        id=1,
        contact_id=1,
        phone="+998901234567",
        country_code="UZ",
        is_primary=is_primary,
        has_whatsapp=has_whatsapp,
        has_telegram=has_telegram,
        telegram_username=telegram_username,
        created_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )


def _card(
    *,
    contact: Contact | None = None,
    phones: list[ContactPhone] | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=contact or _contact(),
        phones=phones if phones is not None else [_phone()],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


# ─────────────────────────────────────────────────────────────────────────
# Main card header
# ─────────────────────────────────────────────────────────────────────────


def test_main_card_full_header_all_fields() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(
        _card(),
        coke_cycle=(18, 21),
        program_type="surrogate",
    )
    # Name bold on first line.
    assert "<b>👩 Маша Иванова</b>" in out
    # Age + city joined by 2 spaces, with 📍 marker.
    assert "28 лет  📍 Ташкент" in out
    # BMI line via format_bmi.
    assert "📏 165/60" in out
    # Blood type with parens; cesarean / children inline.
    assert "🩸 III(+)" in out
    assert "✂️ 2" in out
    assert "👶 1" in out
    # Phone block.
    assert "📞+998901234567" in out
    assert "@masha_ivanova" in out
    # Program line (program bold on main card per §7.6) + counter.
    assert "🎯 <b>Сурмама</b> 18/21" in out


def test_main_card_omits_program_line_when_none() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(_card(), coke_cycle=None, program_type=None)
    assert "🎯" not in out


def test_main_card_omits_coke_counter_when_none() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(
        _card(),
        coke_cycle=None,
        program_type="surrogate",
    )
    assert "🎯 <b>Сурмама</b>" in out
    # No "/21" without an active or last cycle.
    assert "/21" not in out


def test_main_card_hides_empty_optional_fields() -> None:
    _lang_var.set("ru")
    minimal = _card(
        contact=_contact(
            age=None,
            height=None,
            weight=None,
            blood_type=None,
            cesarean_count=None,
            children_count=None,
        ),
        phones=[],
    )
    out = build_main_card_header(minimal, coke_cycle=None, program_type=None)
    # Name still appears.
    assert "<b>👩 Маша Иванова</b>" in out
    # Age + city line still has city if city present.
    assert "📍 Ташкент" in out
    # No BMI / blood / cesarean / children / phones / program lines.
    for missing in ["📏", "🩸", "✂️", "👶", "📞", "🎯"]:
        assert missing not in out


def test_main_card_uz_branch() -> None:
    _lang_var.set("uz")
    out = build_main_card_header(
        _card(),
        coke_cycle=(5, 21),
        program_type="surrogate",
    )
    # Uzbek name still rendered with the `👩` prefix.
    assert "<b>👩 Маша Иванова</b>" in out
    # Uzbek city display via _city_display.
    assert "📍 Toshkent" in out
    # Uzbek age suffix is "yosh" not "лет".
    assert "лет" not in out


def test_main_card_html_escapes_name() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(
        _card(contact=_contact(name="<script>")),
        coke_cycle=None,
        program_type=None,
    )
    assert "<script>" not in out
    assert "&lt;script&gt;" in out


# ─────────────────────────────────────────────────────────────────────────
# Sub-card header (Rule 14)
# ─────────────────────────────────────────────────────────────────────────


def test_sub_card_3_line_layout_full() -> None:
    _lang_var.set("ru")
    out = build_subcard_header(
        _card(),
        coke_cycle=(18, 21),
        program_type="surrogate",
    )
    lines = out.split("\n")
    assert len(lines) == 3
    assert lines[0].startswith("<b>👩 ")
    assert "лет  📍" in lines[1]
    assert lines[2].startswith("🎯 ")
    # Program NOT bold on sub-card per §7.6.
    assert "<b>Сурмама</b>" not in out
    # Counter present.
    assert "18/21" in lines[2]


def test_sub_card_omits_program_line_when_none() -> None:
    _lang_var.set("ru")
    out = build_subcard_header(_card(), coke_cycle=None, program_type=None)
    lines = out.split("\n")
    assert len(lines) == 2  # name + age/city only
    assert all("🎯" not in line for line in lines)


def test_sub_card_does_not_emit_bmi_or_phones() -> None:
    _lang_var.set("ru")
    out = build_subcard_header(_card(), coke_cycle=None, program_type=None)
    for missing in ["📏", "🩸", "✂️", "👶", "📞"]:
        assert missing not in out


# -- Phase S15c1 — program_type wired through build_main_card_text -------


def test_main_card_renders_program_line_for_surrogate_donor() -> None:
    _lang_var.set("ru")
    from potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )

    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🎯 <b>Сурмама + донор</b>" in text


def test_main_card_program_line_downgrades_after_donor_rejection() -> None:
    _lang_var.set("ru")
    from potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )
    from potential.models.candidate_event import CandidateEvent
    from potential.models.enums import EventType

    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )
    rejected = CandidateEvent.model_validate(
        {
            "id": 5,
            "contact_id": 1,
            "event_type": EventType.ANALYSIS_DONOR_RESULT.value,
            "payload": {"verdict": "rejected"},
            "created_at": datetime(2026, 5, 22, tzinfo=timezone.utc),
            "created_by": 8600100901,
        },
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[rejected],
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🎯 <b>Сурмама</b>" in text
    assert "донор" not in text
