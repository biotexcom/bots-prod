"""Property tests for the adopt merge rules — the invariants, for ANY input.

The unit file (`test_adopt_helpers.py`) pins the owner's examples; this one
proves the LOCKED §6/§20 invariants hold for every generated phone set, so a
mutation of the merge arithmetic or the ⭐ ladder cannot slip past on inputs
nobody thought to write down.
"""

from __future__ import annotations

from datetime import UTC, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.call_bot.services.adopt import merge_phones
from apps.call_bot.services.contact_form_service import PhoneUpdate
from libs.core.phone import normalize_phone, parse_uz_phone
from libs.models.contact_phone import ContactPhone

NOW = datetime(2026, 7, 1, tzinfo=UTC)
CAP = 10

# Digits-distinct numbers; the `+`-or-not prefix is drawn independently so the
# SAME number in two spellings can meet itself across the existing/entered line.
_uz_digits = st.integers(min_value=0, max_value=9999).map(lambda n: f"99890111{n:04d}")
_ge_digits = st.integers(min_value=0, max_value=9999).map(lambda n: f"99557107{n:04d}")
_spelled = st.booleans()


def _existing_row(digits: str, plus: bool, primary: bool) -> ContactPhone:
    return ContactPhone(
        id=1,
        contact_id=1,
        phone=("+" + digits) if plus else digits,
        country_code="UZ" if digits.startswith("998") else "GE",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        created_at=NOW,
    )


def _entered_row(digits: str, plus: bool, primary: bool) -> PhoneUpdate:
    return PhoneUpdate(
        phone=("+" + digits) if plus else digits,
        country_code="UZ" if digits.startswith("998") else "GE",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


@st.composite
def _phone_sets(draw: st.DrawFn) -> tuple[list[ContactPhone], list[PhoneUpdate]]:
    """An existing card (≤ CAP rows, ≤ 1 ⭐) + an entered form (≥ 1 row, one ⭐)."""
    pool = st.one_of(_uz_digits, _ge_digits)
    existing_digits = draw(
        st.lists(pool, min_size=0, max_size=CAP, unique=True),
    )
    entered_digits = draw(st.lists(pool, min_size=1, max_size=CAP, unique=True))
    has_existing_star = bool(existing_digits) and draw(_spelled)
    existing_star = (
        draw(st.integers(min_value=0, max_value=len(existing_digits) - 1))
        if has_existing_star
        else None
    )
    entered_star = draw(st.integers(min_value=0, max_value=len(entered_digits) - 1))
    existing = [
        _existing_row(d, draw(_spelled), primary=(i == existing_star))
        for i, d in enumerate(existing_digits)
    ]
    entered = [
        _entered_row(d, draw(_spelled), primary=(i == entered_star))
        for i, d in enumerate(entered_digits)
    ]
    return existing, entered


@given(sets=_phone_sets())
@settings(max_examples=200)
def test_merge_invariants_hold_for_any_phone_set(
    sets: tuple[list[ContactPhone], list[PhoneUpdate]],
) -> None:
    existing, entered = sets
    merged = merge_phones(existing, entered, cap=CAP)
    kept_keys = [normalize_phone(r["phone"]) for r in merged.rows]

    # No digit key twice — «+998…» and «998…» are one number (LOCKED §5).
    assert len(kept_keys) == len(set(kept_keys))
    # The cap holds and the surplus arithmetic balances (LOCKED §20).
    assert len(merged.rows) <= CAP
    union = {normalize_phone(p.phone) for p in existing} | {
        normalize_phone(p.phone) for p in entered
    }
    assert merged.dropped == len(union) - len(merged.rows)
    # An EXISTING number is never lost (LOCKED §6).
    for p in existing:
        assert normalize_phone(p.phone) in kept_keys
    # Exactly one ⭐ survives.
    assert sum(1 for r in merged.rows if r["is_primary"]) == 1
    # Dialability is computed from the KEPT set, nothing else.
    assert merged.has_uz_phone == any(
        parse_uz_phone(r["phone"]) is not None for r in merged.rows
    )


@given(sets=_phone_sets())
@settings(max_examples=200)
def test_the_star_ladder_is_the_documented_order(
    sets: tuple[list[ContactPhone], list[PhoneUpdate]],
) -> None:
    """⭐: the manager's mark → the first Uzbek number → the former ⭐ → row 0."""
    existing, entered = sets
    merged = merge_phones(existing, entered, cap=CAP)
    kept_keys = [normalize_phone(r["phone"]) for r in merged.rows]
    star = kept_keys[next(i for i, r in enumerate(merged.rows) if r["is_primary"])]

    marked = next(normalize_phone(p.phone) for p in entered if p.is_primary)
    former = next((normalize_phone(p.phone) for p in existing if p.is_primary), None)
    first_uz = next(
        (
            k
            for k, r in zip(kept_keys, merged.rows, strict=True)
            if parse_uz_phone(r["phone"])
        ),
        None,
    )
    if marked in kept_keys:
        assert star == marked
    elif first_uz is not None:
        assert star == first_uz
    elif former in kept_keys:
        assert star == former
    else:
        assert star == kept_keys[0]
