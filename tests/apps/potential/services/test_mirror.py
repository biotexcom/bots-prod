"""The instant mirror, manager half (fix-3 §4.8).

Live 2026-07-30: the lab pressed «Пришла», the row landed — and the manager's
open card kept showing yesterday until she left it and came back.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import structlog.testing

from apps.potential.adapters.mirror_writer import MirrorEventWriter
from apps.potential.models.enums import EventType
from apps.potential.repositories.redis_potential_session import (
    SCREEN_CARD,
    SCREEN_DIALOG,
    SCREEN_LIST,
    SCREEN_SUBMENU_A,
    SCREEN_SUBMENU_B,
)
from apps.potential.services.mirror import (
    MirrorDeps,
    MirrorService,
    drain_pending_mirror_pushes,
    mirror_skip,
)

_MODULE = "apps.potential.features.potential_pipeline.render.main_card"
_SUB_A = "apps.potential.features.potential_pipeline.render.sub_track_a_menu"
_SUB_B = "apps.potential.features.potential_pipeline.render.sub_track_b_menu"
_LIST = "apps.potential.features.potential_pipeline.render.list_view"
_MANAGER = 77
_CONTACT = 101


def _service(
    *,
    manager_id: int | None = _MANAGER,
    main_msg_id: int | None = 500,
    opened_contact_id: int | None = _CONTACT,
    current_screen: str | None = SCREEN_CARD,
    card_fetcher: AsyncMock | None = None,
    list_fetcher: AsyncMock | None = None,
) -> MirrorService:
    pool = AsyncMock()
    pool.fetchval.return_value = manager_id
    session = AsyncMock()
    session.get_handler_state.return_value = (
        main_msg_id,
        {
            "page": 0,
            "filter": None,
            "opened_contact_id": opened_contact_id,
            "search_query": None,
            "sub_filter": None,
            "current_screen": current_screen,
            "lang": "ru",
        },
    )
    fetcher = card_fetcher or AsyncMock()
    fetcher.fetch_card.return_value = MagicMock()
    settings = MagicMock()
    settings.call.webapp_url = ""

    @contextlib.asynccontextmanager
    async def _deps() -> AsyncIterator[MirrorDeps]:
        yield MirrorDeps(
            pool=pool,
            bot=AsyncMock(),
            session=session,
            card_fetcher=fetcher,
            settings=settings,
            list_fetcher=list_fetcher,
        )

    return MirrorService(deps=_deps)


async def test_an_open_card_is_repainted_where_it_stands() -> None:
    svc = _service()
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_called_once()
    assert render.call_args.args[1] == _MANAGER
    assert render.call_args.kwargs["msg_id"] == 500


async def test_the_repaint_wears_the_card_owners_language() -> None:
    # Live 2026-08-01: «пришла» pressed in the hard-UZ lab group repainted the
    # manager's card in Uzbek. The mirror renders with the language stored at
    # the owner's own screen write — and restores the ambient one after, so
    # the LAB surface it runs inside is not flipped in return.
    from libs.core.i18n import _lang_var

    svc = _service()
    seen: list[str] = []
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        render.side_effect = lambda *a, **k: seen.append(_lang_var.get())
        token = _lang_var.set("uz")  # the lab handler's residue
        try:
            await svc.on_event(_CONTACT, "lab_came", {})
            assert _lang_var.get() == "uz"  # the lab context is untouched
        finally:
            _lang_var.reset(token)
    assert seen == ["ru"]


async def test_a_manager_looking_at_another_girl_gets_nothing() -> None:
    svc = _service(opened_contact_id=999)
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_not_called()


async def test_a_closed_screen_gets_nothing() -> None:
    svc = _service(main_msg_id=None)
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_not_called()


async def test_the_brain_dialog_is_never_painted_over() -> None:
    # She is mid-sentence with the brain: a card painted over her conversation
    # would be worse than a stale one (owner 2026-07-30).
    svc = _service(current_screen=SCREEN_DIALOG)
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_not_called()


async def test_the_track_b_sub_card_repaints_itself_not_the_card() -> None:
    svc = _service(current_screen=SCREEN_SUBMENU_B)
    with (
        patch(f"{_SUB_B}.fire_and_forget_sub_track_b_menu_render") as sub_b,
        patch(f"{_MODULE}.fire_and_forget_card_render") as card,
    ):
        await svc.on_event(_CONTACT, "lab_came", {})
    sub_b.assert_called_once()
    assert sub_b.call_args.kwargs["msg_id"] == 500
    card.assert_not_called()


async def test_the_track_a_sub_card_repaints_its_own_screen() -> None:
    svc = _service(current_screen=SCREEN_SUBMENU_A)
    with (
        patch(f"{_SUB_A}.fire_and_forget_sub_track_a_menu_render") as sub_a,
        patch(f"{_MODULE}.fire_and_forget_card_render") as card,
    ):
        await svc.on_event(_CONTACT, "came", {})
    sub_a.assert_called_once()
    card.assert_not_called()


async def test_the_list_repaints_the_page_she_is_reading() -> None:
    # On the list there is no opened girl — the page holds many, and the event
    # belongs to one of them.
    lister = AsyncMock()
    svc = _service(
        current_screen=SCREEN_LIST, opened_contact_id=None, list_fetcher=lister
    )
    with patch(f"{_LIST}.fire_and_forget_list_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    lister.fetch_page.assert_awaited_once()
    render.assert_called_once()
    assert render.call_args.kwargs["msg_id"] == 500


async def test_a_container_without_the_list_provider_skips_the_list_quietly() -> None:
    """Post-work (test-analyzer gap 5): list_fetcher=None is the DOCUMENTED
    degrade — the LIST screen skips with a debug reason, never an ERROR page."""
    svc = _service(
        current_screen=SCREEN_LIST, opened_contact_id=None, list_fetcher=None
    )
    with (
        patch(f"{_LIST}.fire_and_forget_list_render") as render,
        structlog.testing.capture_logs() as logs,
    ):
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_not_called()
    assert any(
        e["event"] == "mirror_push_skipped" and e.get("reason") == "no_list"
        for e in logs
    )
    assert not any(e["event"] == "mirror_push_failed" for e in logs)


async def test_an_unassigned_girl_gets_nothing() -> None:
    svc = _service(manager_id=None)
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        await svc.on_event(_CONTACT, "lab_came", {})
    render.assert_not_called()


async def test_the_pressers_own_event_is_skipped() -> None:
    # Her press handler already redraws the card; a second edit would repaint
    # it underneath her finger.
    svc = _service()
    with (
        patch(f"{_MODULE}.fire_and_forget_card_render") as render,
        mirror_skip(_MANAGER),
    ):
        await svc.on_event(_CONTACT, "sent_to_lab", {})
    render.assert_not_called()


async def test_a_mirror_failure_never_reaches_the_writer() -> None:
    # The event is already committed — a broken repaint may cost pixels, never
    # a lab press or a doctor verdict.
    fetcher = AsyncMock()
    fetcher.fetch_card.side_effect = RuntimeError("render is down")
    svc = _service(card_fetcher=fetcher)
    with structlog.testing.capture_logs() as logs:
        await svc.on_event(_CONTACT, "lab_came", {})  # must not raise
    assert any(
        e["event"] == "mirror_push_failed" and e["log_level"] == "error" for e in logs
    )


async def test_the_writer_fires_the_mirror_after_a_successful_append() -> None:
    mirror = MagicMock()
    repo = MirrorEventWriter(AsyncMock(), mirror=mirror)
    with patch(
        "apps.potential.repositories.candidate_events_repo."
        "CandidateEventsRepository.append",
        new_callable=AsyncMock,
        return_value=7,
    ):
        got = await repo.append(
            contact_id=_CONTACT,
            event_type=EventType.SENT_TO_LAB,
            payload={"send_id": 9},
            created_by=_MANAGER,
        )
    assert got == 7
    mirror.fire.assert_called_once_with(_CONTACT, "sent_to_lab", {"send_id": 9})


async def test_a_failed_append_fires_nothing() -> None:
    mirror = MagicMock()
    repo = MirrorEventWriter(AsyncMock(), mirror=mirror)
    with (
        patch(
            "apps.potential.repositories.candidate_events_repo."
            "CandidateEventsRepository.append",
            new_callable=AsyncMock,
            side_effect=RuntimeError("FK violation"),
        ),
        contextlib.suppress(RuntimeError),
    ):
        await repo.append(
            contact_id=_CONTACT,
            event_type=EventType.SENT_TO_LAB,
            payload={},
            created_by=_MANAGER,
        )
    mirror.fire.assert_not_called()


async def test_fire_is_supervised_and_drainable() -> None:
    svc = _service()
    with patch(f"{_MODULE}.fire_and_forget_card_render") as render:
        svc.fire(_CONTACT, "lab_came", {})
        await drain_pending_mirror_pushes()
    render.assert_called_once()


async def test_the_lab_sink_fires_the_mirror_on_its_raw_insert() -> None:
    from apps.potential.adapters.lab_sink import EventCandidateLabSink

    mirror = MagicMock()
    pool = AsyncMock()
    sink = EventCandidateLabSink(pool, mirror=mirror)
    payload: dict[str, Any] = {"send_id": 9}

    # the private write choke point IS the unit under test here
    await sink._append(
        contact_id=_CONTACT,
        event_type=EventType.LAB_CAME,
        payload=payload,
        created_by=1,
        send_id=9,
    )

    mirror.fire.assert_called_once_with(_CONTACT, "lab_came", payload)


async def test_the_doctor_sink_fires_the_mirror_on_a_program_switch() -> None:
    """Post-work (reviewer finding 2): the doctor-decided switch is the SAME
    event type the manager-side switch mirrors — both write paths must repaint
    her card and rebuild the announced panel, not just one of them."""
    from apps.potential.adapters.doctor_sink import EventCandidateDoctorSink

    mirror = MagicMock()
    pool = AsyncMock()
    pool.fetchval.return_value = 41  # the inserted event id
    sink = EventCandidateDoctorSink(pool, AsyncMock(), mirror=mirror)

    await sink.program_switched_by_doctor(
        contact_id=_CONTACT,
        program="donor",
        prev_program="surrogate",
        motivation="age",
        created_by=1,
        dialog_id=None,
    )

    mirror.fire.assert_called_once_with(
        _CONTACT,
        "program_switched",
        {"program": "donor", "prev_program": "surrogate"},
    )


# ---- item o: the LAB half — board card + topic title follow her identity -----


def _lab_service(
    *,
    lab: AsyncMock | None,
    active_send_id: int | None = 9,
    announced: dict[str, Any] | None = None,
) -> MirrorService:
    pool = AsyncMock()
    pool.fetchval.side_effect = [None, active_send_id]  # assigned_to, then send id
    pool.fetchrow.return_value = announced  # the announced send + her program
    session = AsyncMock()
    settings = MagicMock()
    settings.call.webapp_url = ""

    @contextlib.asynccontextmanager
    async def _deps() -> AsyncIterator[MirrorDeps]:
        yield MirrorDeps(
            pool=pool,
            bot=AsyncMock(),
            session=session,
            card_fetcher=AsyncMock(),
            settings=settings,
            lab=lab,
        )

    return MirrorService(deps=_deps)


async def test_a_transfer_repaints_the_lab_board_and_topic() -> None:
    lab = AsyncMock()
    svc = _lab_service(lab=lab)

    await svc.on_event(_CONTACT, "contact_reassigned", {})

    lab.repaint_identity.assert_awaited_once_with(9)


async def test_a_girl_with_no_active_send_leaves_the_lab_alone() -> None:
    lab = AsyncMock()
    svc = _lab_service(lab=lab, active_send_id=None)

    await svc.on_event(_CONTACT, "contact_reassigned", {})

    lab.repaint_identity.assert_not_awaited()


async def test_an_ordinary_event_never_repaints_the_lab() -> None:
    # A reschedule already rebuilds the surface through cancel+create; only
    # IDENTITY changes need this arm.
    lab = AsyncMock()
    svc = _lab_service(lab=lab)

    await svc.on_event(_CONTACT, "sent_to_lab", {})

    lab.repaint_identity.assert_not_awaited()


async def test_a_container_without_the_lab_port_still_pushes_the_manager() -> None:
    svc = _lab_service(lab=None)
    await svc.on_event(_CONTACT, "contact_reassigned", {})  # must not raise


# ---- item n: a switch before «Пришла» re-cuts the announced send -------------


async def test_a_program_switch_rebuilds_her_announced_send() -> None:
    lab = AsyncMock()
    svc = _lab_service(lab=lab, announced={"send_id": 9, "program_type": "donor"})

    await svc.on_event(_CONTACT, "program_switched", {})

    lab.rebuild_send_program.assert_awaited_once_with(9, "donor")
    lab.repaint_identity.assert_not_awaited()


async def test_a_program_switch_without_an_announced_send_is_quiet() -> None:
    # No open send to re-cut: the tool refuses the switch after her first
    # accepted analysis, and a finished send is nobody's to re-cut.
    lab = AsyncMock()
    svc = _lab_service(lab=lab, announced=None)

    await svc.on_event(_CONTACT, "program_switched", {})

    lab.rebuild_send_program.assert_not_awaited()


def test_the_rebuild_query_covers_announced_and_arrived_sends() -> None:
    # primary-and-transition §4.4 / C1: the belt now allows an ARRIVED send whose
    # panel is still empty — if this query stayed 'announced'-only the widened
    # belt would be unreachable. Source-grep (testing.md §27), not SQL execution.
    src = Path("apps/potential/services/mirror.py").read_text(encoding="utf-8")
    assert "s.status IN ('announced', 'arrived')" in src


async def test_a_program_the_lab_does_not_know_is_never_pushed() -> None:
    lab = AsyncMock()
    svc = _lab_service(lab=lab, announced={"send_id": 9, "program_type": "донор"})

    with structlog.testing.capture_logs() as logs:
        await svc.on_event(_CONTACT, "program_switched", {})

    lab.rebuild_send_program.assert_not_awaited()
    assert any(entry["event"] == "mirror_lab_program_unknown" for entry in logs)


async def test_a_transfer_never_rebuilds_the_panel() -> None:
    lab = AsyncMock()
    svc = _lab_service(lab=lab)

    await svc.on_event(_CONTACT, "contact_reassigned", {})

    lab.rebuild_send_program.assert_not_awaited()
