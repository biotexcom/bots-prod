"""SnapshotCollectedSetReader — the apps.lab side of the ф4 CollectedSetReader.

Reads one send's typed snapshot + its ANALYSIS_SLOTTED journal + the files rows
and produces a `CollectedSet` of primitives the doctor conduit consumes. The
per-slot file selection rule (C2, design §4.3) is applied HERE so the doctor
never imports panels or snapshots:
  * analysis  → the slot's current file only;
  * ultrasound → current file (the бланк) + every journal video file;
  * анкета (is_document) → all journal files in TRUE page order (the eye's
    `page_kind`/`page_no` stamps; slotted order where stamps are absent).
"""

from __future__ import annotations

from typing import Literal

import asyncpg
import structlog

from apps.lab.features.board.panels import PanelItem, panel_items
from apps.lab.models.snapshot import Slot
from apps.lab.repositories.lab_repo import LabRepository
from libs.files.repo import FilesRepository
from libs.lab_link import (
    CollectedFile,
    CollectedParameter,
    CollectedSet,
    CollectedSlot,
)

logger = structlog.get_logger(__name__)


class SnapshotCollectedSetReader:
    """Builds a CollectedSet from a send's snapshot + journal + files rows."""

    __slots__ = ("_files", "_pool", "_repo")

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._repo = LabRepository(pool)
        self._files = FilesRepository(pool)
        self._pool = pool

    async def collected_set(self, send_id: int) -> CollectedSet:
        """Read + assemble the fully-collected lab set for `send_id`."""
        snapshot = await self._repo.read_snapshot(send_id)
        send = await self._repo.get(send_id)
        if send is None:
            msg = f"lab_send {send_id} not found"
            raise ValueError(msg)
        panels: dict[str, PanelItem] = {p.id: p for p in panel_items(snapshot.program)}
        slots: list[CollectedSlot] = []
        for slot in snapshot.slots:
            if not slot.filled:
                continue
            panel = panels.get(slot.panel_item)
            kind = panel.kind if panel is not None else "analysis"
            is_document = panel.is_document if panel is not None else False
            files = await self._collect_files(
                send_id, slot, kind=kind, is_document=is_document
            )
            if not files:
                continue
            slots.append(
                CollectedSlot(
                    slot_id=slot.panel_item,
                    label_ru=panel.label_ru if panel is not None else "",
                    kind=kind,
                    is_document=is_document,
                    form_date=slot.form_date,
                    conclusion=slot.conclusion,
                    recommendation=slot.recommendation,
                    has_finding=slot.has_finding,
                    parameters=tuple(
                        CollectedParameter(
                            name=p.name,
                            value=p.value,
                            unit=p.unit,
                            reference=p.reference,
                            flag=p.flag,
                        )
                        for p in slot.parameters
                    ),
                    files=tuple(files),
                )
            )
        return CollectedSet(
            send_id=send_id,
            program=snapshot.program.value,
            passport_file_id=send.passport_file_id,
            passport_name=snapshot.passport_name,
            slots=tuple(slots),
        )

    async def _collect_files(
        self, send_id: int, slot: Slot, *, kind: str, is_document: bool
    ) -> list[CollectedFile]:
        journal = await self._journal_file_ids(send_id, slot.panel_item)
        if is_document:
            ids = await self._document_page_order(send_id, slot.panel_item)
            if not ids:
                ids = journal or ([slot.file_id] if slot.file_id else [])
            return [await self._resolve_file(fid, send_id) for fid in ids]
        if kind == "ultrasound":
            files: list[CollectedFile] = []
            seen: set[str] = set()
            if slot.file_id:
                files.append(await self._resolve_file(slot.file_id, send_id))
                seen.add(slot.file_id)
            for fid in journal:
                if fid in seen:
                    continue
                resolved = await self._resolve_file(fid, send_id)
                if resolved.file_kind == "video":
                    files.append(resolved)
                    seen.add(fid)
            return files
        # plain analysis: the current file only
        if slot.file_id:
            return [await self._resolve_file(slot.file_id, send_id)]
        return []

    async def _document_page_order(self, send_id: int, panel_item: str) -> list[str]:
        """The анкета file ids in TRUE page order (owner 2026-08-17).

        The eye stamps each slotted sheet with its shape and the page number
        PRINTED on it (`page_kind` / `page_no` in the ANALYSIS_SLOTTED payload).
        Order: header first, numbered pages by their printed number, unnumbered
        pages in slotted order, trailer last — so «лист N» in the doctor pack
        follows the questionnaire, not the upload order. Rows without any page
        metadata (pre-change journals) sort by slotted order alone."""
        rows = await self._pool.fetch(
            "SELECT payload->>'file_id' AS fid, payload->>'page_kind' AS kind, "
            "(payload->>'page_no')::int AS no "
            "FROM call_bot.lab_events "
            "WHERE send_id=$1 AND event_type='analysis_slotted' "
            "AND payload->>'panel_item'=$2 ORDER BY id",
            send_id,
            panel_item,
        )
        ranks = {"header": 0, "trailer": 2}

        def _key(idx_row: tuple[int, asyncpg.Record]) -> tuple[int, float, int]:
            idx, row = idx_row
            no = row["no"]
            return (
                ranks.get(row["kind"] or "", 1),
                float(no) if no is not None else float("inf"),
                idx,
            )

        return [
            row["fid"] for _, row in sorted(enumerate(rows), key=_key) if row["fid"]
        ]

    async def _journal_file_ids(self, send_id: int, panel_item: str) -> list[str]:
        rows = await self._pool.fetch(
            "SELECT payload->>'file_id' AS fid FROM call_bot.lab_events "
            "WHERE send_id=$1 AND event_type='analysis_slotted' "
            "AND payload->>'panel_item'=$2 ORDER BY id",
            send_id,
            panel_item,
        )
        return [r["fid"] for r in rows if r["fid"]]

    async def _resolve_file(self, file_id: str, send_id: int) -> CollectedFile:
        record = await self._files.by_telegram_file_id(file_id)
        if record is None:
            logger.warning(
                "collected_set_file_row_missing", file_id=file_id, send_id=send_id
            )
            return CollectedFile(
                file_id=file_id, file_kind="document", size_bytes=None, gs_uri=None
            )
        mime = record.mime or ""
        file_kind: Literal["photo", "document", "video"]
        if mime.startswith("video/"):
            file_kind = "video"
        elif mime.startswith("image/"):
            file_kind = "photo"
        else:
            file_kind = "document"
        return CollectedFile(
            file_id=file_id,
            file_kind=file_kind,
            size_bytes=record.size_bytes,
            gs_uri=record.gs_uri,
        )
