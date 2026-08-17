"""SnapshotCollectedSetReader — the CollectedSetReader adapter (ф4 T4, real PG).

Verifies the C2 per-slot file selection rule: analysis = current file only;
ultrasound = current file + journal video files; анкета (is_document) = all
journal files in slotted order; plus the file_kind / size / gs_uri pass-through.
"""

from __future__ import annotations

import asyncpg
import pytest

from apps.lab.adapters.collected_set import SnapshotCollectedSetReader
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    LabSnapshot,
    Parameter,
    Slot,
    build_initial_snapshot,
)
from apps.lab.repositories.lab_repo import LabRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_file(
    pool: asyncpg.Pool,
    *,
    tg_id: str,
    mime: str | None,
    size: int | None,
    gs: str | None,
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.files "
        "(category, telegram_file_id, gs_uri, content_hash, mime, size_bytes, source) "
        "VALUES ('analysis_form', $1, $2, $3, $4, $5, 'lab')",
        tg_id,
        gs,
        f"hash-{tg_id}",
        mime,
        size,
    )


def _snapshot_with(*slots: Slot) -> LabSnapshot:
    base = build_initial_snapshot(LabProgram.SURROGATE, passport_name="IVANOVA")
    by_item = {s.panel_item: s for s in slots}
    merged = [by_item.get(s.panel_item, s) for s in base.slots]
    return base.model_copy(update={"slots": merged})


async def _insert_slotted_event(
    pool: asyncpg.Pool,
    *,
    send_id: int,
    panel_item: str,
    file_id: str,
    page_kind: str | None = None,
    page_no: int | None = None,
) -> None:
    payload: dict[str, object] = {
        "file_id": file_id,
        "panel_item": panel_item,
        "verdict": "accepted",
    }
    if page_kind is not None:
        payload["page_kind"] = page_kind
    if page_no is not None:
        payload["page_no"] = page_no
    await pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload, created_by) "
        "VALUES ($1, 'analysis_slotted', $2, 1)",
        send_id,
        payload,
    )


async def test_collected_set_selection_per_slot_kind(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=7, program="surrogate", passport_file_id="passport-x"
    )
    snap = _snapshot_with(
        Slot(
            panel_item="blood_group_rh",
            filled=True,
            file_id="an1",
            parameters=[
                Parameter(
                    name="Группа", value="II+", unit="", reference="", flag="normal"
                )
            ],
        ),
        Slot(panel_item="us_pelvis", filled=True, file_id="usb", has_finding=False),
        Slot(panel_item="anketa", filled=True, file_id="page2"),
    )
    await repo.set_snapshot(send_id, snap)

    # journal: ultrasound бланк + one video; анкета two pages (slotted order)
    await _insert_slotted_event(
        db_pool, send_id=send_id, panel_item="us_pelvis", file_id="usb"
    )
    await _insert_slotted_event(
        db_pool, send_id=send_id, panel_item="us_pelvis", file_id="usv"
    )
    await _insert_slotted_event(
        db_pool, send_id=send_id, panel_item="anketa", file_id="page1"
    )
    await _insert_slotted_event(
        db_pool, send_id=send_id, panel_item="anketa", file_id="page2"
    )
    await _seed_file(db_pool, tg_id="an1", mime="image/jpeg", size=1000, gs="gs://an1")
    await _seed_file(
        db_pool, tg_id="usb", mime="application/pdf", size=2000, gs="gs://usb"
    )
    await _seed_file(
        db_pool, tg_id="usv", mime="video/mp4", size=50_000_000, gs="gs://usv"
    )
    await _seed_file(db_pool, tg_id="page1", mime="image/jpeg", size=10, gs="gs://p1")
    await _seed_file(db_pool, tg_id="page2", mime="image/jpeg", size=20, gs="gs://p2")

    cs = await SnapshotCollectedSetReader(db_pool).collected_set(send_id)

    assert cs.send_id == send_id
    assert cs.program == "surrogate"
    assert cs.passport_file_id == "passport-x"
    assert cs.passport_name == "IVANOVA"
    by_slot = {s.slot_id: s for s in cs.slots}

    blood = by_slot["blood_group_rh"]
    assert blood.kind == "analysis" and blood.is_document is False
    assert [(f.file_id, f.file_kind) for f in blood.files] == [("an1", "photo")]
    assert blood.files[0].size_bytes == 1000 and blood.files[0].gs_uri == "gs://an1"
    assert blood.label_ru == "Группа крови + резус-фактор"
    assert blood.parameters[0].value == "II+"

    us = by_slot["us_pelvis"]
    assert us.kind == "ultrasound"
    # current бланк first, then the journal video (dedup, slotted order)
    assert [(f.file_id, f.file_kind) for f in us.files] == [
        ("usb", "document"),
        ("usv", "video"),
    ]

    anketa = by_slot["anketa"]
    assert anketa.is_document is True
    assert [f.file_id for f in anketa.files] == ["page1", "page2"]  # slotted order


async def test_anketa_pages_follow_their_printed_numbers_not_upload_order(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """Owner 2026-08-17: «чётко сложил листы анкеты по точным номерам». The eye
    stamps each sheet's shape + printed number into the journal; the reader
    lays them header → numbered pages → trailer, whatever order the lab worker
    uploaded them in. An unnumbered mid-pack sheet keeps its slotted position
    at the end of the numbered run."""
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=7, program="surrogate", passport_file_id="p"
    )
    snap = _snapshot_with(Slot(panel_item="anketa", filled=True, file_id="pg-tr"))
    await repo.set_snapshot(send_id, snap)
    # upload order: trailer, page 3, header, page 2 — deliberately shuffled
    await _insert_slotted_event(
        db_pool,
        send_id=send_id,
        panel_item="anketa",
        file_id="pg-tr",
        page_kind="trailer",
    )
    await _insert_slotted_event(
        db_pool,
        send_id=send_id,
        panel_item="anketa",
        file_id="pg-3",
        page_kind="question",
        page_no=3,
    )
    await _insert_slotted_event(
        db_pool,
        send_id=send_id,
        panel_item="anketa",
        file_id="pg-hd",
        page_kind="header",
    )
    await _insert_slotted_event(
        db_pool,
        send_id=send_id,
        panel_item="anketa",
        file_id="pg-2",
        page_kind="question",
        page_no=2,
    )
    for tg_id in ("pg-tr", "pg-3", "pg-hd", "pg-2"):
        await _seed_file(
            db_pool, tg_id=tg_id, mime="image/jpeg", size=1, gs=f"gs://{tg_id}"
        )

    cs = await SnapshotCollectedSetReader(db_pool).collected_set(send_id)
    by_slot = {s.slot_id: s for s in cs.slots}
    assert [f.file_id for f in by_slot["anketa"].files] == [
        "pg-hd",
        "pg-2",
        "pg-3",
        "pg-tr",
    ]


async def test_collected_set_missing_file_row_degrades_to_document(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=7, program="surrogate", passport_file_id="p"
    )
    snap = _snapshot_with(
        Slot(panel_item="cbc_esr", filled=True, file_id="orphan"),
    )
    await repo.set_snapshot(send_id, snap)
    # no files row for "orphan"

    cs = await SnapshotCollectedSetReader(db_pool).collected_set(send_id)
    by_slot = {s.slot_id: s for s in cs.slots}
    orphan = by_slot["cbc_esr"].files[0]
    assert orphan.file_kind == "document"
    assert orphan.size_bytes is None and orphan.gs_uri is None


async def test_collected_set_ultrasound_degrades_when_journal_empty(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Legacy snapshot: an ultrasound slot with no ANALYSIS_SLOTTED events →
    # degrade to the current file only (the бланк).
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=7, program="surrogate", passport_file_id="p"
    )
    snap = _snapshot_with(
        Slot(panel_item="us_pelvis", filled=True, file_id="lonely_blank"),
    )
    await repo.set_snapshot(send_id, snap)
    await _seed_file(
        db_pool, tg_id="lonely_blank", mime="image/jpeg", size=5, gs="gs://lb"
    )

    cs = await SnapshotCollectedSetReader(db_pool).collected_set(send_id)
    by_slot = {s.slot_id: s for s in cs.slots}
    assert [f.file_id for f in by_slot["us_pelvis"].files] == ["lonely_blank"]


async def test_the_donor_slice_reader_is_gone() -> None:
    """fix-5 F2-68 case-3 INVERSION: `donor_slice` used to hand the second doctor
    only the donor panel slots. Role separation is absolute now — every forward
    carries the WHOLE collected set, so the partial reader retires with the
    donor-try node it served."""
    from apps.lab.adapters.collected_set import SnapshotCollectedSetReader

    assert not hasattr(SnapshotCollectedSetReader, "donor_slice")
