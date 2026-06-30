"""Callback prefixes are unique and short."""

from __future__ import annotations

from apps.ad_telegram.features.intake.callbacks import (
    AdCancel,
    AdEdit,
    AdStart,
    AdSubmit,
)


def test_prefixes_unique() -> None:
    prefixes = {
        AdStart.__prefix__,
        AdSubmit.__prefix__,
        AdEdit.__prefix__,
        AdCancel.__prefix__,
    }
    assert len(prefixes) == 4


def test_edit_field_roundtrips() -> None:
    packed = AdEdit(field="name").pack()
    assert AdEdit.unpack(packed).field == "name"
    assert len(packed.encode("utf-8")) <= 64
