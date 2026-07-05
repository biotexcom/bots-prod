"""E2E — the buttonless brain-conducted producer (1c §4.4).

Happy path: open card → 🧪 → type the request → the mocked brain answers with
a confirm + [[CONFIRM]] → ✅ → the mock's CONFIRMED turn invokes the REAL
send_to_lab tool (real services + real PG underneath) → lab board photo hits
the mock server, SENT_TO_LAB persisted, dialog collapses to the main card.
Failure path: the ✅ turn does NOTHING → the C7 outcome seatbelt banners and
reopens input (`brain_dialog_outcome_missing` at ERROR)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import asyncpg
import pytest
import structlog.testing

from apps.potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
    PotListOpen,
)
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.repositories.passport_repo import PassportRepository
from db.migrate import run_migrations
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.llm.mcp.registry import all_tools
from libs.templates.main_keyboard import TabSwitch

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007


def _confirm_reply(lab_id: int) -> str:
    # The dispatch confirm carries the REQUIRED [[FACTS:]] line (№16b,
    # dialog-output.md) — the adapter cross-checks it against the committed
    # SENT_TO_LAB payload after ✅.
    facts = (
        f'{{"appointment_date": "2026-07-10", "lab_id": {lab_id},'
        f' "program": "surrogate"}}'
    )
    return (
        f"Отправляю **Анну** в Zilola на 2026-07-10.\n[[FACTS: {facts}]]\n[[CONFIRM]]"
    )


async def _seed_lab(pool: asyncpg.Pool) -> int:
    await pool.execute("DELETE FROM call_bot.lab_partner_operators")
    await pool.execute("DELETE FROM call_bot.lab_partners")
    lab_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id, board_topic_id, panel)
        VALUES ('Zilola', 'Ташкент', 'uz', -1001234567, 3, 'surrogate')
        RETURNING id
        """
    )
    return lab_id


async def _seed_girl(pool: asyncpg.Pool) -> tuple[int, int]:
    from tests.conftest import create_test_contact_pg

    contact = await create_test_contact_pg(pool, name="Анна Producer E2E")
    await pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    await pool.execute(
        """
        INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)
        VALUES ($1, '998901112233', true)
        """,
        contact.id,
    )
    repo = CandidateEventsRepository(pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    passport_id = await PassportRepository(pool).insert(
        contact_id=contact.id,
        surname="KARIMOVA",
        given_name="ANNA",
        patronymic=None,
        dob=date(2000, 1, 2),
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-passport-e2e",
        file_row_id=None,
        created_by=_TID,
    )
    return contact.id, passport_id


def _brain(
    *, contact_id: int, lab_id: int, passport_id: int, act_on_confirm: bool
) -> Any:
    """The mocked manager-operator: turn 1 → confirm text; the CONFIRMED turn
    invokes the REAL send_to_lab tool function (simulating the brain's tool
    call) when `act_on_confirm`."""

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        if prompt == "CONFIRMED":
            if act_on_confirm:
                tool = next(t for t in all_tools() if t.name == "send_to_lab")
                out = await tool.run(
                    {
                        "contact_id": contact_id,
                        "lab_id": lab_id,
                        "program": "surrogate",
                        "appointment_date": "2026-07-10",
                        "passport_id": passport_id,
                        "full_ru": "сдаёт на суррогатство",
                        "full_uz": "",
                    },
                    kw["tool_context"],
                )
                assert "sent:" in out["content"][0]["text"], out
            yield StreamEvent(kind="end", text="готово")
            return
        yield StreamEvent(kind="end", text=_confirm_reply(lab_id))

    return _send


async def _enter_dialog_and_type(e2e_bot: Any, contact_id: int) -> None:
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    await e2e_bot.click_button(
        AnalysesMenuSub(action=AnalysesMenuAction.ANALYSES).pack()
    )
    await e2e_bot.send_message("сдаёт на суррогатство завтра")


async def test_producer_happy_path_sends_to_lab(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    lab_id = await _seed_lab(test_pool)
    contact_id, passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _brain(
        contact_id=contact_id,
        lab_id=lab_id,
        passport_id=passport_id,
        act_on_confirm=True,
    )
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)
    # the brain's confirm card is on screen with [✅ Подтверждаю]
    convo = e2e_bot.get_conversation()
    assert any("Отправляю" in (m.text or "") for m in convo), [m.text for m in convo]

    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    # 1. the SENT_TO_LAB event row exists with the full payload
    row = await test_pool.fetchrow(
        """
        SELECT payload FROM call_bot.candidate_events
        WHERE contact_id = $1 AND event_type = 'sent_to_lab'
        """,
        contact_id,
    )
    assert row is not None
    # 2. the lab board got the passport photo (real SendService → mock server)
    photos = e2e_bot._server.tracker.get_send_photo_requests()
    assert any(str(p.data.get("chat_id")) == "-1001234567" for p in photos), (
        "lab board sendPhoto missing"
    )
    # 3. the send row is linked to the contact (mig lab/003)
    send_contact = await test_pool.fetchval(
        "SELECT contact_id FROM call_bot.lab_sends ORDER BY id DESC LIMIT 1"
    )
    assert send_contact == contact_id
    # 4. the dialog collapsed back to the main card (the 🧪 track line is on
    # the LAST visible bot message — the fresh anchor)
    last_bot = e2e_bot.get_bot_messages()[-1]
    assert "🧪" in (last_bot.text or ""), last_bot.text


async def test_producer_confirm_without_outcome_banners(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    lab_id = await _seed_lab(test_pool)
    contact_id, passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _brain(
        contact_id=contact_id,
        lab_id=lab_id,
        passport_id=passport_id,
        act_on_confirm=False,  # the ✅ turn does NOTHING → outcome missing
    )
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)
    with structlog.testing.capture_logs() as logs:
        await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())
    assert any(
        e["event"] == "brain_dialog_outcome_missing" and e["log_level"] == "error"
        for e in logs
    ), [e["event"] for e in logs]
    # no SENT_TO_LAB row was written
    count = await test_pool.fetchval(
        """
        SELECT count(*) FROM call_bot.candidate_events
        WHERE contact_id = $1 AND event_type = 'sent_to_lab'
        """,
        contact_id,
    )
    assert count == 0
    # the banner reopened the dialog (error text visible in chat)
    convo = e2e_bot.get_conversation()
    assert any("Не получилось обработать" in (m.text or "") for m in convo), [
        m.text for m in convo
    ]
