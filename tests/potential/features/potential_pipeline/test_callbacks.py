"""Callback data boundary tests -- must fit into 64 UTF-8 bytes."""

import pytest
from aiogram.filters.callback_data import CallbackData

from potential.features.potential_pipeline.callbacks import (
    CardAction,
    FilterCategory,
    FlowStep,
    PotCard,
    PotFilterMeta,
    PotFilterPick,
    PotFlow,
    PotListOpen,
    PotListPage,
)
from potential.models.enums import PotFilterAction


@pytest.mark.parametrize(
    "cb,desc",
    [
        (PotListPage(page=999), "max pagination page"),
        (PotListOpen(contact_id=9_999_999_999_999_999), "worst-case contact id"),
        (
            PotFilterPick(category=FilterCategory.TRACK_B),
            "longest filter category",
        ),
        (PotFilterMeta(action=PotFilterAction.BACK_TO_LIST), "longest filter meta"),
        (PotCard(action=CardAction.RETURN_TO_QUEUE), "longest card action"),
        (PotFlow(step=FlowStep.SAVE_MANUAL), "longest flow step"),
    ],
)
def test_callback_fits_in_64_bytes(cb: CallbackData, desc: str) -> None:
    packed = cb.pack()
    assert len(packed.encode("utf-8")) <= 64, (
        f"{desc}: {len(packed.encode())} bytes in {packed!r}"
    )


def test_pot_list_page_round_trip() -> None:
    packed = PotListPage(page=3).pack()
    unpacked = PotListPage.unpack(packed)
    assert unpacked.page == 3


def test_pot_card_round_trip() -> None:
    packed = PotCard(action=CardAction.FINAL).pack()
    unpacked = PotCard.unpack(packed)
    assert unpacked.action == CardAction.FINAL


def test_pot_list_open_round_trip() -> None:
    packed = PotListOpen(contact_id=42).pack()
    unpacked = PotListOpen.unpack(packed)
    assert unpacked.contact_id == 42


def test_pot_filter_pick_round_trip() -> None:
    packed = PotFilterPick(category=FilterCategory.TRACK_A).pack()
    unpacked = PotFilterPick.unpack(packed)
    assert unpacked.category == FilterCategory.TRACK_A


def test_pot_filter_meta_round_trip() -> None:
    packed = PotFilterMeta(action=PotFilterAction.OPEN).pack()
    unpacked = PotFilterMeta.unpack(packed)
    assert unpacked.action == PotFilterAction.OPEN
