"""Universal header builder tests."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.enums import BloodType, City, ContactStatus
from apps.potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from apps.potential.features.potential_pipeline.render.header import (
    _age_city_line,
    build_main_card_header,
    build_subcard_header,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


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
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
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
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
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
        period=PeriodState(),
        coke=CokeState(),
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
        program_type="surrogate",
    )
    # Bug 9: unified обзвон-style anketa block — title, phones on top,
    # label-per-line fields, standalone BMI, blood as stored form (III+).
    assert out.startswith("📋 Анкета")
    assert "👤 Маша Иванова" in out
    assert "🏙 Ташкент" in out
    assert "🎂 Возраст: 28" in out
    assert "📏 Рост: 165 см" in out
    assert "⚖️ Вес: 60 кг" in out
    assert "📊 ИМТ: 22.0" in out
    assert "👶 Детей: 1" in out
    assert "🏥 Кесарево: 2" in out
    assert "🩸 Группа крови: III+" in out
    assert "📞+998901234567" in out
    assert "@masha_ivanova" in out
    assert "🎯 <b>Сурмама</b>" in out


def test_main_card_omits_program_line_when_none() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(_card(), program_type=None)
    assert "🎯" not in out


def test_main_card_program_line_no_coke_counter() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(
        _card(),
        program_type="surrogate",
    )
    assert "🎯 <b>Сурмама</b>" in out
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
    out = build_main_card_header(minimal, program_type=None)
    # Name still appears (plain, no bold — обзвон style).
    assert "👤 Маша Иванова" in out
    # City still shown when present.
    assert "🏙 Ташкент" in out
    # No age / height / weight / BMI / children / cesarean / blood / phones /
    # program lines when their values are None.
    for missing in ["🎂", "📏", "⚖️", "📊", "👶", "🏥", "🩸", "📞", "🎯"]:
        assert missing not in out


def test_main_card_uz_branch() -> None:
    _lang_var.set("uz")
    out = build_main_card_header(
        _card(),
        program_type="surrogate",
    )
    # Name rendered plain (обзвон style) in the unified block.
    assert "👤 Маша Иванова" in out
    # Uzbek city display via _city_display.
    assert "🏙 Toshkent" in out
    # Uzbek age label is "Yosh" not "Возраст".
    assert "Yosh: 28" in out
    assert "Возраст" not in out


def test_main_card_html_escapes_name() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(
        _card(contact=_contact(name="<script>")),
        program_type=None,
    )
    assert "<script>" not in out
    assert "&lt;script&gt;" in out


# ─────────────────────────────────────────────────────────────────────────
# Sub-card header (Rule 14)
# ─────────────────────────────────────────────────────────────────────────


def test_sub_card_4_line_layout_full() -> None:
    """S23a §18: sub-card header now has bold program + blank line separator."""
    _lang_var.set("ru")
    out = build_subcard_header(
        _card(),
        program_type="surrogate",
    )
    lines = out.split("\n")
    assert len(lines) == 4
    assert lines[0].startswith("<b>👩 ")
    assert "лет  📍" in lines[1]
    assert lines[2] == ""
    assert lines[3].startswith("🎯 ")
    assert "<b>Сурмама</b>" in out


def test_sub_card_omits_program_line_when_none() -> None:
    _lang_var.set("ru")
    out = build_subcard_header(_card(), program_type=None)
    lines = out.split("\n")
    assert len(lines) == 2
    assert all("🎯" not in line for line in lines)


def test_sub_card_does_not_emit_bmi_or_phones() -> None:
    _lang_var.set("ru")
    out = build_subcard_header(_card(), program_type=None)
    for missing in ["📏", "🩸", "✂️", "👶", "📞"]:
        assert missing not in out


# -- Phase S15c1 — program_type wired through build_main_card_text -------


def test_phones_render_above_name_in_unified_block() -> None:
    # Bug 9: phone block sits directly under the «📋 Анкета» title, above the
    # name line — обзвон-style layout (no blank line between medical and phones).
    _lang_var.set("ru")
    out = build_main_card_header(_card(), program_type="surrogate")
    lines = out.split("\n")
    phone_idx = next(i for i, ln in enumerate(lines) if "📞" in ln)
    name_idx = next(i for i, ln in enumerate(lines) if "👤" in ln)
    assert phone_idx < name_idx


def test_blank_line_between_phones_and_program() -> None:
    _lang_var.set("ru")
    out = build_main_card_header(_card(), program_type="surrogate")
    lines = out.split("\n")
    program_idx = next(i for i, ln in enumerate(lines) if "🎯" in ln)
    assert lines[program_idx - 1] == ""


def test_main_card_renders_program_line_for_surrogate_donor() -> None:
    _lang_var.set("ru")
    from apps.potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )

    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🎯 <b>Сурмама + донор</b>" in text


def test_main_card_program_line_downgrades_after_donor_rejection() -> None:
    _lang_var.set("ru")
    from apps.potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )
    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.enums import EventType

    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    rejected = CandidateEvent(
        id=5,
        contact_id=1,
        event_type=EventType.ANALYSIS_DONOR_RESULT,
        payload={"verdict": "rejected"},
        created_at=datetime(2026, 5, 22, tzinfo=UTC),
        created_by=8600100901,
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[rejected],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🎯 <b>Сурмама</b>" in text
    assert "донор" not in text


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (1, "1 год"),
        (2, "2 года"),
        (5, "5 лет"),
        (21, "21 год"),
        (33, "33 года"),
        (40, "40 лет"),
    ],
)
def test_age_suffix_is_pluralised_ru(age: int, expected: str) -> None:
    """fix-2 ledger 12 (owner «да сделай»): the card header printed «33 лет»."""
    _lang_var.set("ru")
    assert _age_city_line(age, None) == expected


def test_age_suffix_is_invariant_in_uz() -> None:
    """UZ «yosh» does not decline — the plural rule is RU-only."""
    _lang_var.set("uz")
    assert _age_city_line(33, None) == "33 yosh"


def test_card_header_age_is_pluralised_and_bilingual() -> None:
    """The §4.14 sweep site: formatting.py hardcoded «лет» OUTSIDE _t —
    both the plural bug and a templates.md §11 violation."""
    _lang_var.set("ru")
    assert "33 года" in format_card_header(_contact(age=33), [])
    _lang_var.set("uz")
    assert "33 yosh" in format_card_header(_contact(age=33), [])
