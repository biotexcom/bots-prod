"""Tests for transfer flow handlers."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from structlog.testing import capture_logs

from apps.potential.errors import ReassignTargetMissingError, ReassignWriteError
from apps.potential.features.potential_pipeline.callbacks import TransferCb
from apps.potential.features.potential_pipeline.handlers import transfer_flow
from apps.potential.features.potential_pipeline.handlers.transfer_flow import (
    handle_transfer_cb,
    show_transfer_screen,
)
from apps.potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)
from libs.core.errors import BaseAppError
from libs.models.enums import ManagerRole


def _make_manager(tid: int, name: str) -> MagicMock:
    m = MagicMock()
    m.telegram_id = tid
    m.pseudonym = name
    return m


@pytest.mark.asyncio
async def test_transfer_screen_shows_managers() -> None:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=1)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=100)

    card = MagicMock()
    manager_repo = AsyncMock()
    manager_repo.get_active_by_role.return_value = [
        _make_manager(1, "Текущий"),
        _make_manager(2, "Мавлуда"),
        _make_manager(3, "Ислом"),
    ]

    with (
        patch(
            "apps.potential.features.potential_pipeline.handlers.transfer_flow.edit_message",
            new_callable=AsyncMock,
        ),
        patch(
            "apps.potential.features.potential_pipeline.handlers.transfer_flow.build_main_card_text",
            return_value="card text",
        ),
    ):
        await show_transfer_screen(cb, card, manager_repo, tid=1)
    manager_repo.get_active_by_role.assert_awaited_once_with(ManagerRole.TRAINEE)


@pytest.mark.asyncio
async def test_transfer_screen_no_managers_popup() -> None:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=1)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=100)

    card = MagicMock()
    manager_repo = AsyncMock()
    manager_repo.get_active_by_role.return_value = [
        _make_manager(1, "Текущий"),
    ]

    await show_transfer_screen(cb, card, manager_repo, tid=1)
    cb.answer.assert_awaited_once()


def _cb(tid: int = 1, msg_id: int = 100) -> MagicMock:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=tid)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=msg_id)
    return cb


def _deps(
    opened_contact_id: int | None,
) -> tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock, MagicMock]:
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": opened_contact_id}
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = MagicMock()
    reassigner = AsyncMock()
    list_fetcher = AsyncMock()
    main_msg = AsyncMock()
    settings = MagicMock()
    settings.call.webapp_url = "https://example/webapp"
    return session, card_fetcher, reassigner, list_fetcher, main_msg, settings


@pytest.mark.asyncio
async def test_back_button_rerenders_main_card() -> None:
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)

    with patch.object(transfer_flow, "fire_and_forget_card_render") as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=0),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    card_fetcher.fetch_card.assert_awaited_once_with(contact_id=55, telegram_id=1)
    render.assert_called_once()
    reassigner.reassign.assert_not_called()


@pytest.mark.asyncio
async def test_successful_transfer_sets_success_popup() -> None:
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.return_value = "Мавлуда"

    with (
        patch.object(transfer_flow, "fetch_list_preserving_ui", new_callable=AsyncMock),
        patch.object(
            transfer_flow, "render_list", new_callable=AsyncMock
        ) as render_list,
    ):
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    reassigner.reassign.assert_awaited_once_with(
        contact_id=55, from_manager_id=1, to_manager_id=2
    )
    assert ca.text == TransferTemplates.success("Мавлуда")
    # Success returns the manager to the list view with tabs unblocked — without
    # these the post-transfer UI transition could regress unnoticed.
    render_list.assert_awaited_once()
    main_msg.set_anchor_block.assert_awaited_once_with(1, blocked_tabs=frozenset())


@pytest.mark.asyncio
async def test_stale_session_shows_honest_popup_no_render() -> None:
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(None)

    with patch.object(transfer_flow, "fire_and_forget_card_render") as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    assert ca.text == TransferTemplates.transfer_failed()
    render.assert_not_called()
    card_fetcher.fetch_card.assert_not_called()
    reassigner.reassign.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc", [ReassignTargetMissingError("gone"), ReassignWriteError("db")]
)
async def test_reassign_failure_shows_honest_popup_and_rerenders(
    exc: BaseAppError,
) -> None:
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.side_effect = exc

    with patch.object(transfer_flow, "fire_and_forget_card_render") as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    assert ca.text == TransferTemplates.transfer_failed()
    card_fetcher.fetch_card.assert_awaited_once_with(contact_id=55, telegram_id=1)
    render.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("exc", "event", "level"),
    [
        (ReassignTargetMissingError("gone"), "transfer_target_missing", "warning"),
        (ReassignWriteError("db"), "transfer_failed", "error"),
    ],
)
async def test_reassign_failure_logs_at_correct_severity(
    exc: BaseAppError, event: str, level: str
) -> None:
    # Load-bearing for Bug 1: the recoverable UserError stays OUT of the error
    # topic (warning) while the InfraError reaches it (logger.exception → error).
    # A regression collapsing both branches to one level would silently drop
    # infra write-failures from the error topic — the misleading-failure this
    # phase set out to remove.
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.side_effect = exc

    with (
        patch.object(transfer_flow, "fire_and_forget_card_render"),
        capture_logs() as cap,
    ):
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    matching = [e for e in cap if e["event"] == event]
    assert len(matching) == 1
    assert matching[0]["log_level"] == level


@pytest.mark.asyncio
async def test_unexpected_error_propagates_not_caught() -> None:
    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.side_effect = RuntimeError("bug")

    with pytest.raises(RuntimeError):
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )
