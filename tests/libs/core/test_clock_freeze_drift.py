"""Drift-lock: business-clock consumers must FREEZE the clock in their tests.

testing.md #16 / timezone.md: business code reads the shared clock
(`business_today()` / `now_tashkent()` / `now_kyiv()`); tests patch it.
The 1c Post-work donor-age regression showed the failure mode this guards:
an age test computed from the REAL clock stays green today and silently stops
guarding the 31-year boundary as its fixture DOBs age — no signal, ever.

Ratchet rule: for every prod module under `apps/`/`libs/` whose source calls
the clock, IF its mirror test file exists (`tests/<path>/test_<name>.py`), the
test source must contain a freeze marker — `frozen_now`, a patch/mention of
the clock function, or an explicit `today=` injection. Legacy offenders live
in `_LEGACY_UNFROZEN`: REMOVE entries as they get fixed (a stale entry fails
this test); adding one requires a written justification beside it."""

from __future__ import annotations

import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]

_CLOCK_CALL = re.compile(r"\b(?:business_today|now_tashkent|now_kyiv)\(\)")
_FREEZE_MARKER = re.compile(r"frozen_now|business_today|now_tashkent|now_kyiv|today=")

# The one clock module itself + pure formatting helpers that only RECEIVE the
# default and are fully covered via explicit `today=`-style params elsewhere.
_EXEMPT_PROD = frozenset(
    {
        "libs/core/timezone.py",
    }
)

# Legacy unfrozen mirrors as of 2026-07-04 (1c Post-work). Shrink-only.
_LEGACY_UNFROZEN = frozenset(
    {
        "tests/apps/call_bot/services/test_call_service.py",
        "tests/apps/lab/services/test_lab_orphan_sweep.py",
        # ф6 T13: producer_dialog.py dropped business_today() for calendar_strip(),
        # so it is no longer a clock-user — its test left this ratchet.
        "tests/apps/potential/features/potential_pipeline/render/test_flow_screen.py",
        "tests/apps/potential/features/potential_pipeline/render/test_sub_doctor_1st.py",
        "tests/apps/potential/features/potential_pipeline/render/test_sub_donor_verdict.py",
        "tests/apps/potential/services/test_card_service.py",
        "tests/apps/potential/services/test_filter_counts_service.py",
        "tests/apps/potential/services/test_list_service.py",
        "tests/apps/potential/services/test_other_service.py",
        "tests/apps/qa/repositories/test_redis_qa_session.py",
        "tests/libs/files/test_capture.py",
    }
)


def _mirror_test(prod: Path) -> Path:
    return _REPO / "tests" / prod.parent / f"test_{prod.name}"


def _clock_prod_files() -> list[Path]:
    files: list[Path] = []
    for root in ("apps", "libs"):
        for f in (_REPO / root).rglob("*.py"):
            if "__pycache__" in f.parts:
                continue
            rel = f.relative_to(_REPO)
            if str(rel) in _EXEMPT_PROD:
                continue
            if _CLOCK_CALL.search(f.read_text(encoding="utf-8")):
                files.append(rel)
    assert files, "clock grep found nothing — the drift-lock regex broke"
    return files


def test_clock_users_have_frozen_tests() -> None:
    unfrozen: set[str] = set()
    for prod in _clock_prod_files():
        test_file = _mirror_test(prod)
        if not test_file.is_file():
            continue  # no mirror test — out of this lock's reach
        if not _FREEZE_MARKER.search(test_file.read_text(encoding="utf-8")):
            unfrozen.add(str(test_file.relative_to(_REPO)))

    new_offenders = unfrozen - _LEGACY_UNFROZEN
    assert not new_offenders, (
        "New business-clock consumer whose mirror test never freezes the clock "
        "(testing.md #16 — patch frozen_now / business_today or inject today=): "
        f"{sorted(new_offenders)}"
    )

    stale_allowlist = _LEGACY_UNFROZEN - unfrozen
    assert not stale_allowlist, (
        "These _LEGACY_UNFROZEN entries are fixed (or gone) — remove them so "
        f"the ratchet only shrinks: {sorted(stale_allowlist)}"
    )
