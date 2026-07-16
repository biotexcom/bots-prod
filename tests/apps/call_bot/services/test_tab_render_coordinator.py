"""Tests for TabRenderCoordinator (Phase S5c)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import CardDataFetcher, QATabHandler
from apps.call_bot.services.tab_render_coordinator import (
    SwitchResult,
    TabRenderCoordinator,
)
from apps.potential.models.list_page import ListPageData
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import ListPageFetcher
from libs.core.config import CallBotConfig, Settings
from libs.templates.main_keyboard import tab_already_active_popup

TID = 42


def _empty_list_page() -> ListPageData:
    return ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
    )


def _settings() -> Settings:
    s = MagicMock(spec=Settings)
    s.call = MagicMock(spec=CallBotConfig)
    s.call.webapp_url = "https://example.test/webapp"
    return s


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab = AsyncMock(return_value="obzvon")
    s.get_main_msg_id = AsyncMock(return_value=1002)
    s.get_current_contact_id = AsyncMock(return_value=None)
    s.get_adding_contact = AsyncMock(return_value=False)
    s.get_batch = AsyncMock(return_value=[])
    s.save_current_contact_id = AsyncMock()
    return s


@pytest.fixture
def pot_session_mock() -> AsyncMock:
    p = AsyncMock(spec=RedisPotentialSession)
    p.get_ui_state = AsyncMock(
        return_value={"page": 1, "filter": None, "opened_contact_id": None}
    )
    p.save_ui_state = AsyncMock()
    return p


@pytest.fixture
def call_state_mock() -> AsyncMock:
    cs = AsyncMock(spec=RedisCallState)
    cs.get_batch_states = AsyncMock(return_value={})
    return cs


@pytest.fixture
def card_fetcher_mock() -> AsyncMock:
    cf = AsyncMock(spec=CardDataFetcher)
    return cf


@pytest.fixture
def list_fetcher_mock() -> AsyncMock:
    lf = AsyncMock(spec=ListPageFetcher)
    lf.fetch_page = AsyncMock(return_value=_empty_list_page())
    return lf


@pytest.fixture
def main_msg_mock() -> AsyncMock:
    m = AsyncMock(spec=MainMessageService)
    return m


@pytest.fixture
def qa_mock() -> AsyncMock:
    return AsyncMock(spec=QATabHandler)


@pytest.fixture
def coord(
    session_mock: AsyncMock,
    pot_session_mock: AsyncMock,
    call_state_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    list_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
    qa_mock: AsyncMock,
) -> TabRenderCoordinator:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    return TabRenderCoordinator(
        card_fetcher=card_fetcher_mock,
        list_fetcher=list_fetcher_mock,
        main_msg=main_msg_mock,
        session=session_mock,
        pot_session=pot_session_mock,
        call_state=call_state_mock,
        settings=_settings(),
        gate=gate,
        bot=AsyncMock(),
        qa=qa_mock,
    )


# ---------- already-active path ----------


async def test_switch_tab_already_active_returns_popup(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    result = await coord.switch_tab(TID, target="obzvon")
    assert result == SwitchResult(
        already_active=True,
        popup_text=tab_already_active_popup(),
    )


async def test_switch_tab_already_active_does_not_render(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    await coord.switch_tab(TID, target="obzvon")
    main_msg_mock.render_main.assert_not_awaited()


# ---------- obzvon target ----------


async def test_switch_to_obzvon_no_open_contact_renders_batch(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    session_mock.get_batch = AsyncMock(return_value=[])

    result = await coord.switch_tab(TID, target="obzvon")

    assert result == SwitchResult(already_active=False, popup_text=None)
    main_msg_mock.render_main.assert_awaited_once()
    kwargs = main_msg_mock.render_main.await_args.kwargs
    assert kwargs["active_tab"] == "obzvon"
    assert kwargs["main_msg_id"] == 1002


async def test_switch_to_obzvon_card_vanished_falls_back_to_batch(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=555)
    session_mock.get_batch = AsyncMock(return_value=[])
    # ExceptionGroup wraps ContactNotFoundError because the underlying
    # CardDataFetcher uses an asyncio.TaskGroup internally.
    card_fetcher_mock.get_card_data = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=555)])
    )

    result = await coord.switch_tab(TID, target="obzvon")

    assert result.already_active is False
    session_mock.save_current_contact_id.assert_awaited_with(TID, None)
    main_msg_mock.render_main.assert_awaited_once()


async def test_switch_to_obzvon_fires_recompute_after_render(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Instant-repaint wiring (Part B): entering обзвон must fire the background
    # self-heal recompute WITH a rerender closure, and only AFTER the render is
    # awaited — so the rerender guard reads the post-render session (active_tab +
    # main_msg_id persisted). A regression that drops the call, omits the
    # rerender, or moves it before the render would otherwise pass green.
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    order: list[str] = []
    main_msg_mock.render_main = AsyncMock(side_effect=lambda *a, **k: order.append("r"))
    spy = MagicMock(side_effect=lambda *a, **k: order.append("recompute"))
    monkeypatch.setattr(
        "apps.call_bot.services.tab_render_coordinator.fire_and_forget_recompute", spy
    )

    await coord.switch_tab(TID, target="obzvon")

    spy.assert_called_once()
    gate_arg, tid_arg, rerender_arg = spy.call_args.args
    assert gate_arg is coord._gate  # the trainee's gate
    assert tid_arg == TID
    assert callable(rerender_arg)  # a non-None rerender closure was passed
    assert order == ["r", "recompute"]  # fired AFTER the render was awaited


# ---------- potential target ----------


async def test_switch_to_potential_renders_list_and_clears_opened(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    pot_session_mock: AsyncMock,
    list_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    """Phase S18b: no persisted filter → default None (no filter)."""
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    pot_session_mock.get_ui_state = AsyncMock(
        return_value={
            "page": 1,
            "filter": None,
            "opened_contact_id": 777,
            "search_query": None,
            "sub_filter": None,
            "current_screen": None,
        }
    )

    await coord.switch_tab(TID, target="potential")

    list_fetcher_mock.fetch_page.assert_awaited_once_with(
        TID,
        filter_=None,
        page=1,
        search_query=None,
        sub_filter=None,
    )
    pot_session_mock.save_ui_state.assert_awaited_with(
        TID,
        page=1,
        filter_key=None,
        opened_contact_id=None,
        search_query=None,
        sub_filter=None,
    )


async def test_switch_to_potential_applies_session_filter(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    pot_session_mock: AsyncMock,
    list_fetcher_mock: AsyncMock,
) -> None:
    """S18b: tab switch must apply the persisted filter (migrated)."""
    from apps.potential.models.enums import FilterCategory

    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    pot_session_mock.get_ui_state = AsyncMock(
        return_value={
            "page": 2,
            "filter": "track_a",
            "opened_contact_id": None,
            "search_query": None,
            "sub_filter": None,
            "current_screen": None,
        }
    )
    list_fetcher_mock.fetch_page.return_value = ListPageData(
        rows=(MagicMock(unseen_lab_msgs=0, unseen_doctor_msgs=0),),
        page=2,
        total_pages=2,
        total=15,
        filter=FilterCategory.TRACK_A,
        counts={FilterCategory.TRACK_A: 15},
        total_unfiltered=47,
    )

    await coord.switch_tab(TID, target="potential")

    list_fetcher_mock.fetch_page.assert_awaited_once_with(
        TID,
        filter_=FilterCategory.TRACK_A,
        page=2,
        search_query=None,
        sub_filter=None,
    )
    pot_session_mock.save_ui_state.assert_awaited_with(
        TID,
        page=2,
        filter_key="track_a",
        opened_contact_id=None,
        search_query=None,
        sub_filter=None,
    )


# ---------- defensive paths ----------


async def test_switch_no_main_msg_id_returns_without_render(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_main_msg_id = AsyncMock(return_value=None)

    result = await coord.switch_tab(TID, target="obzvon")

    main_msg_mock.render_main.assert_not_awaited()
    assert result.already_active is False
    assert result.popup_text is None


async def test_switch_to_obzvon_with_open_contact_renders_card(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=555)
    card_data = MagicMock()
    card_data.call_state = MagicMock(lang="ru")
    card_data.contact = MagicMock(id=555, disposition=None)
    card_data.contact.id = 555
    card_data.phones = []
    card_fetcher_mock.get_card_data = AsyncMock(return_value=card_data)

    # Note: the fetcher returns a CardData whose render path needs a real
    # CardData shape. We patch `build_card_content` instead to keep the
    # test focused on the coordinator's branching logic.
    from unittest.mock import patch

    with patch(
        "apps.call_bot.services.tab_render_coordinator.build_card_content",
        return_value=("CARD_TEXT", MagicMock()),
    ):
        await coord.switch_tab(TID, target="obzvon")

    card_fetcher_mock.get_card_data.assert_awaited_once_with(TID, 555)
    main_msg_mock.render_main.assert_awaited_once()


async def test_switch_to_obzvon_non_empty_batch_fetches_states(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    call_state_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    """Coverage gap from PR review: non-empty batch path of _fetch_batch."""
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    session_mock.get_batch = AsyncMock(return_value=[1, 2, 3])

    await coord.switch_tab(TID, target="obzvon")

    call_state_mock.get_batch_states.assert_awaited_once_with(TID, [1, 2, 3])
    main_msg_mock.render_main.assert_awaited_once()


async def test_switch_to_obzvon_first_ever_tab_proceeds_to_render(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    """get_active_tab returns None on a fresh session — must NOT short-circuit
    the already-active branch (None != 'obzvon')."""
    session_mock.get_active_tab = AsyncMock(return_value=None)
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    session_mock.get_batch = AsyncMock(return_value=[])

    result = await coord.switch_tab(TID, target="obzvon")

    assert result == SwitchResult(already_active=False, popup_text=None)
    main_msg_mock.render_main.assert_awaited_once()


# ---------- QA tab paths ----------


async def test_switch_to_qa_enters_and_renders(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    qa_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    from libs.models.qa_surface import QaSurface

    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    qa_mock.enter.return_value = QaSurface(text="prompt text", keyboard=None)

    result = await coord.switch_tab(TID, target="qa")

    assert not result.already_active
    assert result.entering_qa
    qa_mock.enter.assert_awaited_once_with(TID)
    main_msg_mock.render_main.assert_awaited_once()


async def test_switch_from_qa_cleans_up(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    qa_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="qa")
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    session_mock.get_batch = AsyncMock(return_value=[])
    qa_mock.cleanup.return_value = [10, 20, 30]

    result = await coord.switch_tab(TID, target="obzvon")

    assert result.leaving_qa
    assert result.cleanup_msg_ids == [10, 20, 30]
    qa_mock.cleanup.assert_awaited_once_with(TID)


async def test_switch_to_qa_already_active(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="qa")

    result = await coord.switch_tab(TID, target="qa")
    assert result.already_active


async def test_switch_to_qa_file_not_found(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    qa_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    qa_mock.enter.side_effect = FileNotFoundError("claude not found")

    result = await coord.switch_tab(TID, target="qa")

    assert result.popup_text is not None
    assert "⚠️" in result.popup_text


async def test_switch_to_obzvon_with_open_card_passes_red_blocked_tabs(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    """Bug #1: switching back to Обзвон forwards the red-block predicate
    (owned by MainMessageService.obzvon_blocked_tabs) through to render_main."""
    from unittest.mock import patch

    session_mock.get_active_tab = AsyncMock(return_value="potential")
    main_msg_mock.obzvon_blocked_tabs = AsyncMock(
        return_value=frozenset({"potential", "qa"})
    )
    card_data = MagicMock()
    card_data.call_state = MagicMock(lang="ru")
    card_data.contact = MagicMock(id=555, disposition=None)
    card_data.phones = []
    card_fetcher_mock.get_card_data = AsyncMock(return_value=card_data)

    with patch(
        "apps.call_bot.services.tab_render_coordinator.build_card_content",
        return_value=("CARD_TEXT", MagicMock()),
    ):
        await coord.switch_tab(TID, target="obzvon")

    main_msg_mock.obzvon_blocked_tabs.assert_awaited_once_with(TID)
    kwargs = main_msg_mock.render_main.await_args.kwargs
    assert kwargs["blocked_tabs"] == frozenset({"potential", "qa"})


async def test_switch_to_obzvon_no_card_passes_empty_blocked_tabs(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    main_msg_mock.obzvon_blocked_tabs = AsyncMock(return_value=frozenset())
    session_mock.get_batch = AsyncMock(return_value=[])

    await coord.switch_tab(TID, target="obzvon")

    main_msg_mock.obzvon_blocked_tabs.assert_awaited_once_with(TID)
    kwargs = main_msg_mock.render_main.await_args.kwargs
    assert kwargs["blocked_tabs"] == frozenset()
