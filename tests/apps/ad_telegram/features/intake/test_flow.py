"""Integration tests for the ad-intake flow via MockTelegramBot."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from structlog.testing import capture_logs

from apps.ad_telegram.features.intake import setup
from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession
from libs.ad_intake import IntakeOutcome, IntakeService
from libs.middleware import ContentFilterMiddleware
from libs.repositories.protocols import ManagerAuthChecker
from tests.mock_server import MockTelegramBot

pytestmark = [pytest.mark.asyncio(loop_scope="function")]


class _Provider(Provider):
    scope = Scope.APP

    def __init__(self, *, bot: Bot, redis: FakeRedis, intake: AsyncMock) -> None:
        super().__init__()
        self._bot = bot
        self._redis = redis
        self._intake = intake

    @provide
    def bot(self) -> Bot:
        return self._bot

    @provide
    def storage(self) -> BaseStorage:
        return MemoryStorage()

    @provide
    def session(self) -> RedisAdSession:
        return RedisAdSession(self._redis)

    @provide
    def intake(self) -> IntakeService:
        return self._intake

    @provide(scope=Scope.REQUEST)
    def auth(self) -> ManagerAuthChecker:
        m = AsyncMock(spec=ManagerAuthChecker)
        m.get_by_telegram_id.return_value = None  # test user is NOT a manager
        return m


@pytest_asyncio.fixture
async def harness() -> AsyncIterator[MockTelegramBot]:
    redis = FakeRedis(server=FakeServer(), decode_responses=True)
    intake = AsyncMock(spec=IntakeService)
    intake.submit.return_value = IntakeOutcome(
        kind="created", contact_id=555, manager_pseudonym="Дилноза"
    )
    async with MockTelegramBot(None, user_id=4242) as bot:  # type: ignore[arg-type]
        provider = _Provider(bot=bot.bot, redis=redis, intake=intake)
        container = make_async_container(provider)
        content_mw = ContentFilterMiddleware(default_msg=lambda: "x")
        dp = Dispatcher(
            storage=await container.get(BaseStorage),
            fsm_strategy=FSMStrategy.USER_IN_TOPIC,
        )
        dp.message.outer_middleware(content_mw)
        dp["dishka_container"] = container
        dp.include_router(await setup(container, content_mw))
        setup_dishka(container=container, router=dp, auto_inject=True)
        bot.dispatcher = dp
        bot._intake = intake  # type: ignore[attr-defined]
        try:
            yield bot
        finally:
            await container.close()
            await redis.aclose()


async def _advance_to_summary(bot: MockTelegramBot) -> None:
    await bot.send_message("/start")
    await bot.click_button_by_text("📝 Оставить заявку")
    await bot.send_message("Гулнора")
    await bot.send_message("27")
    await bot.send_message("998 90 123 45 67")


async def test_happy_path_reaches_summary(harness: MockTelegramBot) -> None:
    await _advance_to_summary(harness)
    last = harness.get_last_bot_message()
    assert last is not None
    assert "Гулнора" in (last.text or "")
    assert "27" in (last.text or "")
    harness.assert_last_bot_message_has_button("✅ Отправить")


async def test_submit_creates_and_shows_final(harness: MockTelegramBot) -> None:
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✅ Отправить")
    harness._intake.submit.assert_awaited_once()  # type: ignore[attr-defined]
    last = harness.get_last_bot_message()
    assert last is not None and "Дилноза" in (last.text or "")


async def test_submit_failure_replies_and_logs_no_silent_failure(
    harness: MockTelegramBot,
) -> None:
    # error-handling.md §3 / logging.md §5: a submit error must NOT leave the
    # user in silence — reply with the bilingual fallback, log for the topic,
    # and keep the summary keyboard so she can retry.
    harness._intake.submit.side_effect = RuntimeError("db down")  # type: ignore[attr-defined]
    await _advance_to_summary(harness)
    with capture_logs() as logs:
        await harness.click_button_by_text("✅ Отправить")
    assert any(e["event"] == "ad_lead_submit_failed" for e in logs)
    last = harness.get_last_bot_message()
    assert last is not None and "Заявка не отправилась" in (last.text or "")
    harness.assert_last_bot_message_has_button("✅ Отправить")  # retry still offered


async def test_non_uz_phone_rejected_anchor_unchanged(harness: MockTelegramBot) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    await harness.send_message("Гулнора")
    await harness.send_message("27")
    await harness.send_message("+79161234567")  # foreign → rejected
    assert any(
        "узбекский мобильный" in (m.text or "") for m in harness.get_bot_messages()
    )


@pytest.mark.parametrize("age", ["17", "39", "45"])  # just-below, just-above, far
async def test_out_of_range_age_soft_ends(harness: MockTelegramBot, age: str) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    await harness.send_message("Гулнора")
    with capture_logs() as logs:
        await harness.send_message(age)  # outside 18..38
    assert any(e["event"] == "ad_lead_rejected_age" for e in logs)
    harness._intake.submit.assert_not_awaited()  # type: ignore[attr-defined]
    last = harness.get_last_bot_message()
    assert last is not None and "не можем вас принять" in (last.text or "")


@pytest.mark.parametrize("age", ["18", "38"])  # inclusive boundaries are accepted
async def test_boundary_age_advances_to_phone(
    harness: MockTelegramBot, age: str
) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    await harness.send_message("Гулнора")
    with capture_logs() as logs:
        await harness.send_message(age)
    assert not any(e["event"] == "ad_lead_rejected_age" for e in logs)
    last = harness.get_last_bot_message()
    assert last is not None and "Ваш номер телефона" in (last.text or "")


async def test_non_numeric_age_reprompts(harness: MockTelegramBot) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    await harness.send_message("Гулнора")
    with capture_logs() as logs:
        await harness.send_message("двадцать")  # not digits
    assert any(e["event"] == "ad_lead_age_invalid" for e in logs)
    assert not any(e["event"] == "ad_lead_rejected_age" for e in logs)
    harness._intake.submit.assert_not_awaited()  # type: ignore[attr-defined]


async def test_cancel_restores_greeting_button(harness: MockTelegramBot) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    await harness.click_button_by_text("✖️ Отмена")
    assert any(
        m.get_button_callback_data("📝 Оставить заявку")
        for m in harness.get_bot_messages()
        if m.has_inline_keyboard()
    )


def _has_start_button(harness: MockTelegramBot) -> bool:
    return any(
        m.get_button_callback_data("📝 Оставить заявку")
        for m in harness.get_bot_messages()
        if m.has_inline_keyboard()
    )


async def test_cancel_twice_still_restores_greeting_button(
    harness: MockTelegramBot,
) -> None:
    # Regression: a prior cancel calls clear_flow (wipes the stored greeting id);
    # on_begin must re-persist it so a SECOND cancel can still restore the
    # «Оставить заявку» button instead of dead-ending the user.
    await harness.send_message("/start")
    for _ in range(2):
        await harness.click_button_by_text("📝 Оставить заявку")
        await harness.send_message("Гулнора")
        await harness.send_message("27")  # now on the phone step
        await harness.click_button_by_text("✖️ Отмена")
    assert _has_start_button(harness)


@pytest.mark.parametrize(
    ("steps", "label"),
    [
        ([], "name"),  # cancel on the name step
        (["Гулнора"], "age"),  # cancel on the age step
        (["Гулнора", "27"], "phone"),  # cancel on the phone step
    ],
)
async def test_cancel_on_any_step_restores_greeting_button(
    harness: MockTelegramBot, steps: list[str], label: str
) -> None:
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    for text in steps:
        await harness.send_message(text)
    await harness.click_button_by_text("✖️ Отмена")
    assert _has_start_button(harness), f"button missing after cancel on {label}"


async def test_edit_name_returns_to_summary(harness: MockTelegramBot) -> None:
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✏️ Исправить")
    await harness.click_button_by_text("✏️ Имя")
    await harness.send_message("Сабина")
    last = harness.get_last_bot_message()
    assert last is not None and "Сабина" in (last.text or "")
    harness.assert_last_bot_message_has_button("✅ Отправить")


async def test_cancel_edit_returns_to_summary(harness: MockTelegramBot) -> None:
    # Cancelling a single-field edit must return to the ready summary card
    # (✅ Отправить / ✏️ Исправить), NOT abort the whole form to the greeting.
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✏️ Исправить")
    await harness.click_button_by_text("✏️ Номер")
    with capture_logs() as logs:
        await harness.click_button_by_text("✖️ Отмена")
    assert any(e["event"] == "ad_lead_edit_cancelled" for e in logs)
    assert not any(e["event"] == "ad_lead_cancelled" for e in logs)
    last = harness.get_last_bot_message()
    assert last is not None and "Гулнора" in (last.text or "")  # summary, fields intact
    harness.assert_last_bot_message_has_button("✅ Отправить")
    harness.assert_last_bot_message_has_button("✏️ Исправить")


async def test_start_always_shows_greeting_even_after_submit(
    harness: MockTelegramBot,
) -> None:
    # /start ALWAYS renders the main greeting + button. The 24h "already
    # submitted" guard no longer lives on /start — so a fresh /start is never a
    # dead end, it just re-shows the entry screen.
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✅ Отправить")
    await harness.send_message("/start")
    last = harness.get_last_bot_message()
    assert last is not None
    assert "Спасибо, что заинтересовались" in (last.text or "")  # greeting body
    assert "уже оставили" not in (last.text or "")  # NOT the submitted guard
    assert _has_start_button(harness)


async def test_repeat_submission_blocked_on_button_not_start(
    harness: MockTelegramBot,
) -> None:
    # The repeat guard moved to the «Оставить заявку» tap. Tapping it keeps the
    # greeting text intact (only its button is dropped) and sends "уже оставили"
    # as a SEPARATE message below.
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✅ Отправить")
    await harness.send_message("/start")
    await harness.click_button_by_text("📝 Оставить заявку")
    last = harness.get_last_bot_message()
    assert last is not None and "уже оставили" in (last.text or "")
    # greeting body still present; its button is gone
    assert any(
        "Спасибо, что заинтересовались" in (m.text or "")
        for m in harness.get_bot_messages()
    )
    assert not _has_start_button(harness)


async def test_post_final_message_nudges_to_start(harness: MockTelegramBot) -> None:
    # A post-submit message is handled by the global content filter: it replies
    # with the post-submit hint (pointing to /start) for ANY content type and
    # auto-deletes both messages after 3s. No terminal handler involved.
    await _advance_to_summary(harness)
    await harness.click_button_by_text("✅ Отправить")
    await harness.send_message("привет?")
    last = harness.get_last_bot_message()
    assert last is not None and "/start" in (last.text or "")
    assert "24 часа" in (last.text or "")
