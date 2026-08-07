"""E2E — the 1d receive loop (lab milestones → manager card, §D-4 success
criteria).

Three closed loops over the REAL fold + renders + PG, driven through the
production dispatcher (e2e_bot): came → 🔵, collected → 🟢 + deviations,
no-show → 🔴 then a brain-tool close resolves it to standard ❌, and the
💬 unseen badge lights on `lab_message` and clears via `CONVERSATION_READ`.
The lab side is represented by the REAL `EventCandidateLabSink` adapter (the
seam Task 6 built) — no fake events, the exact production payload shapes.
The tools are invoked directly (unit-style bridge): the mocked manager never
spawns real tool subprocesses (testing.md §25)."""

from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.potential.adapters.lab_sink import EventCandidateLabSink
from apps.potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
    PotListOpen,
)
from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.repositories.protocols import EventReader, EventWriter
from db.migrate import run_migrations
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import Surface
from libs.templates.main_keyboard import TabSwitch

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007  # = e2e_bot user_id (the harness's fixed trainee)


async def _seed_dispatched_girl(pool: asyncpg.Pool) -> tuple[int, int]:
    """A girl with an active dispatch: SENT_TO_LAB event + lab_sends row."""
    from tests.conftest import create_test_contact_pg

    contact = await create_test_contact_pg(pool, name="Ирода Receive E2E")
    await pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    repo = CandidateEventsRepository(pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    send_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends
            (lab_id, program, passport_file_id, status, contact_id)
        VALUES (1, 'surrogate', 'tg-pass', 'announced', $1)
        RETURNING id
        """,
        contact.id,
    )
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.SENT_TO_LAB,
        payload={
            "send_id": send_id,
            "lab_id": 1,
            "program": "surrogate",
            "appointment_date": "2026-07-10",
            "full_ru": "сдаёт на суррогатство",
            "full_uz": "",
        },
        created_by=_TID,
    )
    return contact.id, send_id


async def _open_card(e2e_bot: Any, contact_id: int) -> str:
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    text: str = e2e_bot.get_bot_messages()[-1].text or ""
    return text


async def _back_to_list(e2e_bot: Any, contact_id: int) -> str:
    await e2e_bot.click_button(
        PotCard(action=CardAction.BACK_TO_LIST, contact_id=contact_id).pack()
    )
    text: str = e2e_bot.get_bot_messages()[-1].text or ""
    return text


def _tool(name: str) -> Any:
    # Order-robust under xdist: another test may have cleared the module-level
    # tool registry — clear-then-reload (the test_mcp_producer_tools pattern)
    # rebuilds it deterministically before the bridge invocation.
    import importlib

    clear_registry()
    import apps.potential.mcp_producer_tools as mod

    importlib.reload(mod)
    return next(t for t in all_tools() if t.name == name)


def _ctx(container: Any, *, contact_id: int | None = None) -> ToolContext:
    # contact_id is CODE-supplied (finding #1) — the producer dialog sets it
    # on the ToolContext; tools never read it from the brain's args.
    return ToolContext(
        telegram_id=_TID,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
        confirmed=True,
        contact_id=contact_id,
    )


async def test_receive_happy_path_came_then_collected(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    contact_id, send_id = await _seed_dispatched_girl(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    await sink.lab_came(
        contact_id=contact_id, send_id=send_id, came_on=date(2026, 7, 10)
    )
    card = await _open_card(e2e_bot, contact_id)
    assert "🔵" in card, card  # she came — waiting for results

    await sink.analyses_collected(
        contact_id=contact_id,
        send_id=send_id,
        collected_on=date(2026, 7, 11),
        deviations=[
            {
                "panel_item": "ОАК",
                "name": "Гемоглобин",
                "value": "98",
                "unit": "г/л",
                "reference": "120-140",
                "flag": "below",
            },
            # ф3: a УЗИ finding entry rides the SAME collected payload — assert
            # it survives the full production dispatcher onto the rendered card.
            {
                "kind": "finding",
                "panel_item": "us_pelvis_afc",
                "label": "УЗИ малого таза",
                "finding_text": "аденомиоз матки",
            },
        ],
    )
    list_text = await _back_to_list(e2e_bot, contact_id)
    card = await _open_card(e2e_bot, contact_id)
    assert "🟢" in card, card  # closed success
    assert "Гемоглобин" in card, card  # the numeric deviation rides the accordion
    assert "⚠️ УЗИ малого таза: аденомиоз матки" in card, card  # the finding line
    assert "💤" in list_text and "🧪" in list_text, list_text  # idle ✅ 🧪


async def test_no_show_then_brain_close_resolves(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    contact_id, send_id = await _seed_dispatched_girl(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    await sink.lab_no_show(
        contact_id=contact_id, send_id=send_id, on_date=date(2026, 7, 10)
    )
    card = await _open_card(e2e_bot, contact_id)
    assert "🔴" in card, card

    # The manager conducts the resolution in the dialog; the brain's CONFIRMED
    # turn calls close_send — invoked directly here (the bridge; the mocked
    # manager never spawns tools).
    container = e2e_bot.dispatcher["dishka_container"]
    out = await _tool("close_send").run(
        {
            "send_id": send_id,
            "full_ru": "передумала, не будет сдавать",
            "full_uz": "fikridan qaytdi",
        },
        _ctx(container, contact_id=contact_id),
    )
    assert "closed" in out["content"][0]["text"], out

    card = await _open_card(e2e_bot, contact_id)
    assert "❌" in card, card  # standard reasoned close
    assert "🔴" not in card, card  # the red flag resolved


async def test_a_lab_message_lands_as_an_event_and_lights_no_badge(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    contact_id, send_id = await _seed_dispatched_girl(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await e2e_bot.send_message("/start")

    await sink.lab_message(
        contact_id=contact_id,
        send_id=send_id,
        text_uz="Ertaga kelsin",
        text_ru="Пусть придёт завтра",
        file_ids=[],
        created_by=0,
    )
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    list_text = e2e_bot.get_bot_messages()[-1].text or ""
    # T42 (queue §13, step C): NO badge. The manager reads this conversation in
    # her Russian room as it happens; a 💬 counting messages he has already seen
    # elsewhere only teaches him to ignore badges. The EVENT still lands, which
    # is what the read watermark below still operates on.
    assert "💬" not in list_text, list_text

    # The manager's own CONVERSATION_READ still writes its watermark — the
    # doctor lane and the history both rely on it being per-performer.
    container = e2e_bot.dispatcher["dishka_container"]
    async with container() as req:
        writer = await req.get(EventWriter)
        reader = await req.get(EventReader)
        rows = await reader.get_for_contact(contact_id)
        up_to = max(
            ev.id
            for ev in rows
            if ev.event_type is EventType.LAB_MESSAGE
            and ev.payload.get("direction") == "lab"
        )
        await writer.append(
            contact_id=contact_id,
            event_type=EventType.CONVERSATION_READ,
            payload={"performer": "lab", "up_to_event_id": up_to},
            created_by=0,
        )

    list_text = await _back_and_reopen_list(e2e_bot, contact_id)
    assert "💬" not in list_text, list_text


async def _back_and_reopen_list(e2e_bot: Any, contact_id: int) -> str:
    # Re-render the list fresh: open the card and go back.
    await _open_card(e2e_bot, contact_id)
    return await _back_to_list(e2e_bot, contact_id)
