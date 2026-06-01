"""Both contact cards embed the identical shared phone block (Group A).

Covers the design's '⭐ and 💬 coexist on the same line' requirement and the
'both cards produce identical output' guarantee.
"""

from __future__ import annotations

from datetime import UTC, datetime

from call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from call_bot.models.contact import Contact
from call_bot.models.enums import ContactStatus
from libs.i18n import _lang_var
from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block
from potential.features.potential_pipeline.render.header import (
    build_main_card_header,
    build_subcard_header,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


def _phones() -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=1,
            phone="+998901234567",
            country_code="UZ",
            is_primary=True,
            has_whatsapp=True,
            has_telegram=True,
            telegram_username="masha",
            created_at=datetime(2026, 5, 1, tzinfo=UTC),
        ),
    ]


def _contact() -> Contact:
    return Contact(
        id=1,
        name="Anna",
        age=28,
        city=None,
        height=None,
        weight=None,
        blood_type=None,
        cesarean_count=None,
        children_count=None,
        status=ContactStatus.HOT,
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )


def _card(phones: list[ContactPhone]) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=phones,
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def test_star_and_whatsapp_coexist_in_block() -> None:
    block = format_phone_block(_phones())
    assert "⭐" in block
    assert "wa.me/998901234567" in block
    # Same line: ⭐ then 💬 link before the next newline.
    first_line = block.split("\n")[0]
    assert "⭐" in first_line and "wa.me" in first_line


def test_both_cards_embed_identical_block() -> None:
    _lang_var.set("ru")
    phones = _phones()
    block = format_phone_block(phones)

    obzvon = ContactCardTemplates.contact_card(
        name="Anna",
        city=None,
        age=28,
        height=None,
        weight=None,
        children_count=None,
        cesarean_count=None,
        blood_type=None,
        phones=phones,
    )
    potential = build_main_card_header(_card(phones))

    assert block in obzvon
    assert block in potential


def test_subcard_omits_phone_block() -> None:
    # Subcards intentionally do NOT render the phone block — lock that design
    # intent so the byte-identical guarantee can't silently break via a second
    # formatter sneaking phones into a subcard.
    _lang_var.set("ru")
    phones = _phones()
    block = format_phone_block(phones)
    subcard = build_subcard_header(_card(phones))
    assert block not in subcard
    assert "wa.me" not in subcard
    assert "📞" not in subcard
