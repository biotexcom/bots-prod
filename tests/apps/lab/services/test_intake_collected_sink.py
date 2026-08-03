"""mark_collected → CandidateLabSink.analyses_collected with the serialized
deviations payload (1d Task 7) — real repo + snapshot, mocked sink."""

from __future__ import annotations

import asyncio
import dataclasses
from datetime import date
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import pytest
import structlog
from aiogram import Bot
from aiogram.fsm.storage.memory import MemoryStorage
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import Parameter, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.timezone import business_today
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.document_reader import DocumentFacts
from libs.models.enums import BloodType
from libs.telegram.group_sender import GroupSender
from libs.vision.prompt import DocType
from tests.apps.lab.services.conftest import _instant
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_TODAY = date(2026, 7, 8)


async def _make_service(
    db_pool: asyncpg.Pool, *, contact_id: int | None, sink: AsyncMock
) -> tuple[LabIntakeService, LabRepository, int]:
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    deviant = Parameter(
        name="ТТГ",
        value="9.1",
        unit="мкМЕ/мл",
        reference="0.4–4.0",
        flag="above",
        ref_version="DiaLab-2026",
        extraction_confidence="low",
        needs_review=True,
    )
    slots = [
        s.model_copy(
            update={
                "filled": True,
                "parameters": [deviant] if i == 0 else list(s.parameters),
            }
        )
        for i, s in enumerate(snap.slots)
    ]
    await repo.set_snapshot(send_id, snap.model_copy(update={"slots": slots}))
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=555)
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="p/rel.jpg"))
    files = AsyncMock(spec=FilesRepository)
    files.by_telegram_file_id.return_value = None
    svc = LabIntakeService(
        repo=repo,
        bot=bot,
        redis=FakeRedis(server=FakeServer(), decode_responses=True),
        container=AsyncMock(),
        storage=MemoryStorage(),
        capture=AsyncMock(),
        sender=GroupSender(bot, sleeper=_instant),
        files=files,
        operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
        sink=sink,
    )
    return svc, repo, send_id


async def _make_record_service(
    db_pool: asyncpg.Pool, *, contact_id: int | None, sink: AsyncMock
) -> tuple[LabIntakeService, int]:
    """A service over a send with a FRESH (empty) DONOR snapshot, ready for
    `record()` to fill a slot this call."""
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "X"))
    bot = AsyncMock(spec=Bot)
    files = AsyncMock(spec=FilesRepository)
    files.by_telegram_file_id.return_value = None
    svc = LabIntakeService(
        repo=repo,
        bot=bot,
        redis=FakeRedis(server=FakeServer(), decode_responses=True),
        container=AsyncMock(),
        storage=MemoryStorage(),
        capture=AsyncMock(),
        sender=GroupSender(bot, sleeper=_instant),
        files=files,
        operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
        sink=sink,
    )
    return svc, send_id


def _blood_input(
    *, panel_item: str = "blood_group_rh", file_id: str = "bf"
) -> SlottingInput:
    return SlottingInput(
        file_id=file_id,
        name_match=True,
        is_form=True,
        in_panel=True,
        form_date=None,
        decisions=[SlotDecision(panel_item=panel_item, analysis_name="Qon guruhi")],
        seen_description="qon guruhi",
        is_ultrasound=None,
    )


async def test_blood_hook_fires_on_blood_slot_fill(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Blood Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    out = await svc.record(
        send_id=send_id, inp=_blood_input(), operator_id=9, blood_type="III+"
    )

    assert out["verdict"] == "accepted"
    sink.blood_type_verified.assert_awaited_once_with(
        contact_id=contact.id, value="III+", file_id="bf"
    )


async def test_blood_hook_silent_when_no_blood_type(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="No Blood Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.record(send_id=send_id, inp=_blood_input(), operator_id=9)

    sink.blood_type_verified.assert_not_awaited()


async def test_blood_hook_silent_when_other_slot(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # A non-blood slot filled this call with blood_type set → the hook is keyed on
    # the BLOOD slot being filled, so the sink is NOT called.
    contact = await create_test_contact_pg(db_pool, name="Other Slot Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.record(
        send_id=send_id,
        inp=_blood_input(panel_item="amh"),
        operator_id=9,
        blood_type="III+",
    )

    sink.blood_type_verified.assert_not_awaited()


async def test_blood_hook_silent_when_blood_slot_closed_by_earlier_file(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # The hook is gated on the blood slot being closed by THIS file. Once file A
    # closed it, a LATER file B (targeting a different slot) that re-echoes the same
    # blood_type must NOT re-fire the hook — only the file that actually closed the
    # slot reports. Guards the `slot.file_id == inp.file_id` conjunct.
    contact = await create_test_contact_pg(db_pool, name="Blood Twice Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.record(
        send_id=send_id,
        inp=_blood_input(file_id="A"),
        operator_id=9,
        blood_type="III+",
    )
    await svc.record(
        send_id=send_id,
        inp=_blood_input(panel_item="amh", file_id="B"),
        operator_id=9,
        blood_type="III+",
    )

    sink.blood_type_verified.assert_awaited_once_with(
        contact_id=contact.id, value="III+", file_id="A"
    )


async def test_blood_hook_swallows_infra_error(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Blood Infra Girl")
    sink = AsyncMock()
    sink.blood_type_verified.side_effect = asyncpg.PostgresError("potential db down")
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    with structlog.testing.capture_logs() as logs:
        out = await svc.record(
            send_id=send_id, inp=_blood_input(), operator_id=9, blood_type="III+"
        )

    assert out["verdict"] == "accepted"  # best-effort — the lab UI is never broken
    assert any(
        e["event"] == "lab_blood_sink_failed" and e["log_level"] == "error"
        for e in logs
    )


def _svc_over(repo: LabRepository, sink: AsyncMock) -> LabIntakeService:
    bot = AsyncMock(spec=Bot)
    files = AsyncMock(spec=FilesRepository)
    files.by_telegram_file_id.return_value = None
    return LabIntakeService(
        repo=repo,
        bot=bot,
        redis=FakeRedis(server=FakeServer(), decode_responses=True),
        container=AsyncMock(),
        storage=MemoryStorage(),
        capture=AsyncMock(),
        sender=GroupSender(bot, sleeper=_instant),
        files=files,
        operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
        sink=sink,
    )


async def _collect_with_slots(
    db_pool: asyncpg.Pool, sink: AsyncMock, contact_id: int, mutate_slot: Any
) -> dict[str, Any]:
    """Build a DONOR send whose EVERY slot is filled (so mark_collected fires),
    applying `mutate_slot(slot)` to shape the finding/deviation payload, then
    return the kwargs the sink's analyses_collected was called with."""
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p", contact_id=contact_id
    )
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    slots = [mutate_slot(s.model_copy(update={"filled": True})) for s in snap.slots]
    await repo.set_snapshot(send_id, snap.model_copy(update={"slots": slots}))
    # fix-1 F2-59: an ALL-NORMAL panel now needs the operator's live summary
    # before anything is written — pass it unconditionally so this helper keeps
    # exercising the payload shape for clean AND deviating panels alike.
    await _svc_over(repo, sink).mark_collected(
        send_id,
        operator_id=9,
        composed_ru="Все в норме.",
        composed_uz="Hammasi normada.",
    )
    kwargs: dict[str, Any] = sink.analyses_collected.await_args.kwargs
    return kwargs


async def test_collected_payload_includes_findings(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # ф3 §4.4: the collected payload carries BOTH the numeric deviation (existing
    # shape) AND the УЗИ finding entry (kind="finding") in one deviations list.
    contact = await create_test_contact_pg(db_pool, name="Finding Girl")
    sink = AsyncMock()
    deviant = Parameter(
        name="ТТГ", value="9.1", unit="мкМЕ/мл", reference="0.4–4.0", flag="above"
    )

    def mutate(slot):  # type: ignore[no-untyped-def]
        if slot.panel_item == "amh":
            return slot.model_copy(update={"parameters": [deviant]})
        if slot.panel_item == "us_pelvis_afc":
            return slot.model_copy(
                update={"has_finding": True, "conclusion": "аденомиоз матки"}
            )
        return slot

    kwargs = await _collect_with_slots(db_pool, sink, contact.id, mutate)
    devs = kwargs["deviations"]
    assert any(d.get("name") == "ТТГ" and d.get("flag") == "above" for d in devs)
    finding = next(d for d in devs if d.get("kind") == "finding")
    assert finding["panel_item"] == "us_pelvis_afc"
    assert finding["finding_text"] == "аденомиоз матки"
    assert finding["label"] == "УЗИ малого таза + подсчёт антральных фолликулов"


async def test_collected_payload_clean_panel_no_findings(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Clean Girl")
    sink = AsyncMock()

    kwargs = await _collect_with_slots(db_pool, sink, contact.id, lambda s: s)
    assert kwargs["deviations"] == []


async def test_mark_collected_passes_deviations(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Collected Girl")
    sink = AsyncMock()
    with patch(
        "apps.lab.services.lab_intake_service.business_today",
        return_value=_TODAY,
    ):
        svc, _repo, send_id = await _make_service(
            db_pool, contact_id=contact.id, sink=sink
        )
        out = await svc.mark_collected(send_id, operator_id=9)

    assert out == {"ok": True}
    sink.analyses_collected.assert_awaited_once()
    kwargs = sink.analyses_collected.await_args.kwargs
    assert kwargs["contact_id"] == contact.id
    assert kwargs["send_id"] == send_id
    assert kwargs["collected_on"] == _TODAY
    assert kwargs["deviations"] == [
        {
            "panel_item": kwargs["deviations"][0]["panel_item"],
            "name": "ТТГ",
            "value": "9.1",
            "unit": "мкМЕ/мл",
            "reference": "0.4–4.0",
            "flag": "above",
            # Task 17: §9А(в) provenance rides the manager-facing payload too.
            "ref_version": "DiaLab-2026",
            "extraction_confidence": "low",
            "needs_review": True,
        }
    ]


async def test_mark_collected_null_contact_skips_sink(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=None, sink=sink)

    out = await svc.mark_collected(send_id, operator_id=9)

    assert out == {"ok": True}
    sink.analyses_collected.assert_not_awaited()


async def test_mark_collected_sink_failure_never_breaks_lab_ui(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Sink Down Girl")
    sink = AsyncMock()
    # H2: an INFRA failure (connection down) is swallowed — the lab UI keeps
    # working and the milestone replays; a BUG would propagate (separate test).
    sink.analyses_collected.side_effect = ConnectionError("potential db down")
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    with structlog.testing.capture_logs() as logs:
        out = await svc.mark_collected(send_id, operator_id=9)  # must not raise

    assert out == {"ok": True}
    assert any(
        e["event"] == "lab_sink_write_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_already_collected_does_not_resink(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Twice Girl")
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.mark_collected(send_id, operator_id=9)
    await svc.mark_collected(send_id, operator_id=9)  # idempotent repeat

    sink.analyses_collected.assert_awaited_once()


async def test_sink_failure_keeps_flag_false_then_replays(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # H2: a sink infra failure leaves collected_reported False → the NEXT
    # mark_collected (already_collected) replays the report and sets the flag.
    contact = await create_test_contact_pg(db_pool, name="Replay Girl")
    sink = AsyncMock()
    sink.analyses_collected.side_effect = [ConnectionError("down"), None]
    svc, repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.mark_collected(send_id, operator_id=9)  # collects; sink fails
    assert (await repo.read_snapshot(send_id)).collected_reported is False

    await svc.mark_collected(send_id, operator_id=9)  # already_collected → replay
    assert sink.analyses_collected.await_count == 2
    assert (await repo.read_snapshot(send_id)).collected_reported is True


async def test_deviations_bug_propagates_not_swallowed(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # H2: a BUG in the deviations build (not infra) must PROPAGATE, never be
    # masked as a swallowed sink failure.
    contact = await create_test_contact_pg(db_pool, name="Bug Girl")
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    def _boom(_snap: object) -> list[object]:
        raise KeyError("deviations bug")

    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.snapshot_deviations", _boom
    )
    with pytest.raises(KeyError):
        await svc.mark_collected(send_id, operator_id=9)


# ---- primary-and-transition T2: the accepted-analysis boundary hook ---------


async def test_an_accepted_file_reports_the_boundary_to_the_sink(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # §4.1: every ACCEPTED file reports the round's boundary; the sink keeps one
    # row per send, so firing on each accept is the self-heal (grill G1).
    contact = await create_test_contact_pg(db_pool, name="Accepted Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    out = await svc.record(send_id=send_id, inp=_blood_input(), operator_id=9)

    assert out["verdict"] == "accepted"
    sink.analysis_accepted.assert_awaited_once_with(
        contact_id=contact.id,
        send_id=send_id,
        panel_item="blood_group_rh",
        accepted_on=business_today(),
    )


async def test_a_rejected_file_reports_nothing(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # A rejected file fills no slot — the round has not really started, so the
    # boundary stays open (design §4.1: a duplicate/unreadable/foreign file
    # never flips it).
    contact = await create_test_contact_pg(db_pool, name="Rejected Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    out = await svc.record(
        send_id=send_id,
        inp=dataclasses.replace(_blood_input(), in_panel=False),
        operator_id=9,
    )

    assert out["verdict"] != "accepted"
    sink.analysis_accepted.assert_not_awaited()


async def test_a_sink_failure_never_breaks_the_intake(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # The `_report_blood` contract: an INFRA failure is logged loud and
    # swallowed — the lab UI is never broken by the potential side.
    contact = await create_test_contact_pg(db_pool, name="Accept Infra Girl")
    sink = AsyncMock()
    sink.analysis_accepted.side_effect = asyncpg.PostgresError("potential db down")
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    with structlog.testing.capture_logs() as logs:
        out = await svc.record(send_id=send_id, inp=_blood_input(), operator_id=9)

    assert out["verdict"] == "accepted"
    assert out["filled"] == 1
    assert any(
        e["event"] == "lab_accepted_sink_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_the_blood_hook_survives_the_WHOLE_road_from_a_dropped_file(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    """lab-one T15b — the regression this file could not see.

    The three tests above enter at `record()`, BELOW the matcher. When §4.13
    replaced the `record_analysis` tool with the code matcher, the matcher did
    not carry the printed group, so nothing passed `blood_type` any more: the
    hook went dead and every test here stayed green. This one enters where a
    real file enters — `intake_file` — so the road itself is under test.
    """
    contact = await create_test_contact_pg(db_pool, name="Road Blood Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)
    svc._prefetcher = AsyncMock()
    svc._prefetcher.start = MagicMock()  # fire-and-forget, sync — not a coroutine
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={
                "patient_name": "X",
                "analyses": [{"name": "Qon guruhi va rezus omili"}],
                "blood_group": "III+",
            },
            parse_ok=True,
        )
    )

    await svc.intake_file(
        send_id=send_id,
        file_id="bf",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    sink.blood_type_verified.assert_awaited_once_with(
        contact_id=contact.id, value="III+", file_id="bf"
    )


async def test_a_group_the_enum_does_not_know_never_reaches_the_card(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    """lab-one T15b — the wall that came back with the road.

    The enum re-validation lived in the retired `apps/lab/mcp_tools.py`, so
    wiring the eye's printed group straight through would let any string
    overwrite `contacts.blood_type`. The eye reads what is PRINTED, and a form
    can print anything — so the wall belongs at `record()`, the one seam every
    caller passes.
    """
    contact = await create_test_contact_pg(db_pool, name="Garbage Blood Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.record(
        send_id=send_id, inp=_blood_input(), operator_id=9, blood_type="O positive-ish"
    )

    sink.blood_type_verified.assert_not_awaited()


async def test_UNKNOWN_is_not_a_group_either(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    """«Не знаю» is a real enum member and an explicit NON-answer — persisting it
    would overwrite a known group with ignorance (ф3 §4.3)."""
    contact = await create_test_contact_pg(db_pool, name="Unknown Blood Girl")
    sink = AsyncMock()
    svc, send_id = await _make_record_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.record(
        send_id=send_id,
        inp=_blood_input(),
        operator_id=9,
        blood_type=BloodType.UNKNOWN.value,
    )

    sink.blood_type_verified.assert_not_awaited()
