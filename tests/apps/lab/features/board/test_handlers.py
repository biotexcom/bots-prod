"""Board callback handlers — integration via MockTelegramBot (supergroup)."""

from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup,
    InputRichBlockParagraph,
    InputRichMessage,
)
from aiogram.utils.callback_answer import CallbackAnswerMiddleware
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import (
    AiogramMiddlewareData,
    AiogramProvider,
    setup_dishka,
)

from apps.lab.config import LabConfig
from apps.lab.features.board import intake_batch
from apps.lab.features.board.handlers import create_board_router
from apps.lab.features.board.render import card_keyboard
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services import send_locks
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.core.i18n import _lang_var
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant
from tests.mock_server import MockTelegramBot

OPERATOR = 555
GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


@pytest.fixture(autouse=True)
def _fast_intake_collector(monkeypatch: pytest.MonkeyPatch) -> None:
    # The burst collector's quiet window must not real-sleep in tests; its
    # module-level state is process-local — reset per test.
    monkeypatch.setattr(intake_batch, "_QUIET_WINDOW_S", 0)
    for store in (
        intake_batch._BURSTS,
        send_locks._SEND_LOCKS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()


class MockHolder:
    def __init__(self) -> None:
        self.board = AsyncMock(spec=BoardService)
        self.send_svc = AsyncMock(spec=SendService)
        self.repo = AsyncMock(spec=LabRepository)
        self.repo.by_thread.return_value = None  # default: no live send
        self.intake = AsyncMock(spec=LabIntakeService)
        # T26: the arrival pair asks whether the presser is THIS lab's operator.
        self.partners = AsyncMock(spec=LabPartnersRepository)
        self.partners.is_operator.return_value = True
        self.registry = {
            7: LabConfig(
                lab_id=7,
                name="Lab",
                rooms=one_room(GROUP_ID),
            )
        }


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def board(self) -> BoardService:
        return self._holder.board

    @provide
    def send_svc(self) -> SendService:
        return self._holder.send_svc

    @provide
    def registry(self) -> dict[int, LabConfig]:
        return self._holder.registry

    @provide
    def repo(self) -> LabRepository:
        return self._holder.repo

    @provide
    def intake(self) -> LabIntakeService:
        return self._holder.intake

    @provide
    def partners(self) -> LabPartnersRepository:
        return self._holder.partners

    @provide
    def sender(self, data: AiogramMiddlewareData) -> GroupSender:
        # Wrap the SAME update bot the handler would post through, so group
        # sends still reach the mock server (real production wraps the APP Bot).
        return GroupSender(data["bot"], sleeper=_instant)


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    # @flags.callback_answer(pre=False) handlers need the middleware to inject
    # `callback_answer` (production wires this in create_dp).
    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.include_router(create_board_router())
    container = make_async_container(_MockProvider(holder), AiogramProvider())
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _board_kb(
    make_lab_send: Callable[..., LabSend],
    *,
    status: str = "announced",
    program: LabProgram = LabProgram.DONOR,
) -> tuple[LabSend, InlineKeyboardMarkup]:
    _lang_var.set("uz")
    send = make_lab_send(send_id=5, lab_id=7, status=status, program=program)
    return send, card_keyboard(send, place="board", collected=False, jump_url=None)


async def _seed_card(bot: MockTelegramBot, kb: InlineKeyboardMarkup) -> int:
    # queue №10: the card is a rich message, so the fixture seeds one too — a
    # handler test that pressed a button on a photo message would be testing a
    # shape production no longer produces.
    msg = await bot.bot.send_rich_message(
        chat_id=GROUP_ID,
        message_thread_id=BOARD_TOPIC_ID,
        rich_message=InputRichMessage(
            blocks=[InputRichBlockParagraph(text="🤰 · card")]
        ),
        reply_markup=kb,
    )
    return msg.message_id


async def test_arrive_shows_confirm_row(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    _send, kb = _board_kb(make_lab_send)
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("✅ Keldi")
        last = bot.get_last_bot_message()
        assert last is not None and last.reply_markup is not None
        texts = [b["text"] for row in last.reply_markup["inline_keyboard"] for b in row]
        assert any("Ha" in t for t in texts)  # confirm row appeared
    holder.send_svc.mark_came.assert_not_awaited()  # no DB write on the swap


async def test_confirm_came_calls_mark_came(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(send_id=5, lab_id=7, status="announced")
    from apps.lab.features.board.render import confirm_keyboard

    kb = confirm_keyboard(send.id, "came")
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("✅ Ha, keldi")
    holder.send_svc.mark_came.assert_awaited_once_with(5, operator_id=OPERATOR)


async def test_the_arrival_press_mirrors_the_confirm_row_into_every_room(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    """Post-work review (RED-probed): deleting the `_mirror_keyboard` call kept
    all 917 lab tests green — nothing asserted the handler actually carries the
    confirm row into the OTHER room (`77ca09535`'s whole point)."""
    _send, kb = _board_kb(make_lab_send)
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("✅ Keldi")
    holder.board.mirror_arrival_keyboard.assert_awaited_once_with(
        5, origin_group_id=GROUP_ID, confirm="came"
    )


async def test_the_back_out_restores_every_rooms_keyboard(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    """The RESTORE half of the same mirror (post-work review): ◀ Yo'q must put
    the action row back in the twin room too, or a backed-out confirm stays
    pressable there forever."""
    _lang_var.set("uz")
    send, action_kb = _board_kb(make_lab_send)
    from apps.lab.features.board.render import confirm_keyboard

    holder.board.board_keyboard.return_value = action_kb
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, confirm_keyboard(send.id, "came"))
        await bot.click_button_by_text("◀ Yo'q")
    holder.board.mirror_arrival_keyboard.assert_awaited_once_with(
        5, origin_group_id=GROUP_ID, confirm=None
    )


async def test_a_confirm_press_on_a_closed_round_says_so(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    """Post-work review (RED-probed): deleting the refusal branch kept every
    test green — the glue between `mark_came`'s False and the operator-visible
    popup was unpinned. A button that does nothing silently reads as a broken
    bot (`86c0f8041`)."""
    _lang_var.set("uz")
    send = make_lab_send(send_id=5, lab_id=7, status="announced")
    from apps.lab.features.board.render import confirm_keyboard
    from apps.lab.features.board.templates import BoardTemplates

    holder.send_svc.mark_came.return_value = False
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, confirm_keyboard(send.id, "came"))
        await bot.click_button_by_text("✅ Ha, keldi")
        answers = bot.get_callback_answers()
    _lang_var.set("uz")
    assert answers and answers[-1].data.get("text") == (
        BoardTemplates.round_already_closed()
    )


async def test_cancel_restores_action_row_without_db_write(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    # ◀ Yo'q backs out of the confirm row: it puts the action keyboard back via
    # `board_keyboard()` and writes NOTHING to the DB. queue №10 removed the
    # expand state this used to have to restore — the client owns it now — so
    # the back-out only needs the row, and the card body is left untouched.
    _lang_var.set("uz")
    send, action_kb = _board_kb(make_lab_send)
    from apps.lab.features.board.render import confirm_keyboard

    holder.board.board_keyboard.return_value = action_kb
    confirm_kb = confirm_keyboard(send.id, "came")
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, confirm_kb)
        await bot.click_button_by_text("◀ Yo'q")
    holder.board.board_keyboard.assert_awaited_once_with(5)
    holder.send_svc.mark_came.assert_not_awaited()
    holder.send_svc.mark_no_show.assert_not_awaited()


async def test_a_file_before_arrival_is_captured_not_refused(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    """lab-one §4.5: the pre-arrival 🔴 refusal is gone. The file takes the
    SAME capture path; slotting needs ARRIVED, so the matcher escalates it and
    the operator asks the lab about her arrival — a sentence, not a lost file."""
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ANNOUNCED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,  # a personal topic, not the board topic
    ) as bot:
        await bot.send_photo("some-file")
        assert bot.get_last_bot_message() is None  # no refusal, no reply
    holder.intake.journal_drop.assert_awaited()


async def test_file_in_arrived_topic_routes_to_intake(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_photo("some-file")
        await intake_batch.drain_pending_batch_intake()  # flush the burst collector
    holder.intake.intake_file.assert_called_once()
    assert holder.intake.intake_file.call_args.kwargs["send_id"] == 5
    assert holder.intake.intake_file.call_args.kwargs["mime"] == "image/jpeg"


async def test_video_in_arrived_topic_routes_to_intake(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_video("vid-file")
        await intake_batch.drain_pending_batch_intake()  # flush the burst collector
    holder.intake.intake_file.assert_called_once()
    assert holder.intake.intake_file.call_args.kwargs["file_kind"] == "video"
    assert holder.intake.intake_file.call_args.kwargs["mime"] == "video/mp4"


async def test_video_no_longer_refused(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_video("vid-file")
        await intake_batch.drain_pending_batch_intake()
        last = bot.get_last_bot_message()
        # the old "🎞 Video not accepted" refusal must NOT appear
        assert "hozircha qabul qilinmaydi" not in ((last and last.text) or "")
