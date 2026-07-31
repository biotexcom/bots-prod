"""Tests for RedisTraineeSession — Redis hash for trainee batch + UI state."""

import pytest
from fakeredis.aioredis import FakeRedis
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.call_bot.repositories.redis_session import RedisTraineeSession

# Lives in the repositories dir, so the autouse `_with_clean_db` (cleanup_pg)
# wipes the shared Postgres pool for every test here. Without this group mark
# the module runs on a separate xdist worker and its cleanup races real DB
# tests (testing.md §1). Fakeredis-only otherwise.


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


TELEGRAM_ID = 111222333


class TestSaveBatch:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        batch = [1, 2, 3]
        await session.save_batch(TELEGRAM_ID, batch, last_contact_id=3)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == batch

    async def test_get_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_batch(TELEGRAM_ID)
        assert result is None

    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_batch(TELEGRAM_ID, [99], last_contact_id=99)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == [99]

    async def test_different_users_isolated(self, session: RedisTraineeSession) -> None:
        await session.save_batch(111, [1], last_contact_id=1)
        await session.save_batch(222, [2], last_contact_id=2)
        assert await session.get_batch(111) == [1]
        assert await session.get_batch(222) == [2]


class TestLastContactId:
    async def test_saved_with_batch(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [42], last_contact_id=42)
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result == 42

    async def test_returns_none_when_empty(self, session: RedisTraineeSession) -> None:
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result is None


class TestReset:
    async def test_clears_all_fields(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_main_msg_id(TELEGRAM_ID, 999)
        await session.reset(TELEGRAM_ID)
        assert await session.get_batch(TELEGRAM_ID) is None
        assert await session.get_last_contact_id(TELEGRAM_ID) is None
        assert await session.get_main_msg_id(TELEGRAM_ID) is None

    async def test_reset_nonexistent_is_noop(
        self, session: RedisTraineeSession
    ) -> None:
        await session.reset(999)  # should not raise


class TestTtl:
    async def test_save_batch_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1  # -1 = no expiry

    async def test_save_main_msg_id_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_main_msg_id(TELEGRAM_ID, 123)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1


# Hypothesis property-based tests (plan §Test-quality decisions)


@given(tab=st.sampled_from(["obzvon", "potential"]))
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
async def test_active_tab_roundtrip_property(
    session: RedisTraineeSession, tab: str
) -> None:
    await session.save_active_tab(TELEGRAM_ID, tab)  # type: ignore[arg-type]
    assert await session.get_active_tab(TELEGRAM_ID) == tab


@given(
    invalid=st.text(min_size=1, max_size=50).filter(
        lambda s: s not in {"obzvon", "potential"}
    )
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
async def test_active_tab_invalid_returns_none_property(
    session: RedisTraineeSession, redis: FakeRedis, invalid: str
) -> None:
    await redis.hset(  # type: ignore[misc]
        f"call:session:{TELEGRAM_ID}", "active_tab", invalid
    )
    assert await session.get_active_tab(TELEGRAM_ID) is None


def test_redis_trainee_session_does_not_expose_legacy_accessors() -> None:
    """S5b regression: these accessors must be removed."""
    forbidden = {
        "save_call_topic_thread_id",
        "get_call_topic_thread_id",
        "save_onboarding_step",
        "get_onboarding_step",
        "track_msg_id",
        "get_msg_ids",
        "clear_msg_ids",
        "save_msg_id",
        "get_msg_id",
    }
    public = {n for n in dir(RedisTraineeSession) if not n.startswith("_")}
    leaked = forbidden & public
    assert not leaked, f"these accessors must be removed in S5b: {leaked}"


class TestActiveTab:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_active_tab(TELEGRAM_ID, "obzvon")
        assert await session.get_active_tab(TELEGRAM_ID) == "obzvon"
        await session.save_active_tab(TELEGRAM_ID, "potential")
        assert await session.get_active_tab(TELEGRAM_ID) == "potential"

    async def test_missing_returns_none(
        self,
        session: RedisTraineeSession,
    ) -> None:
        assert await session.get_active_tab(TELEGRAM_ID) is None

    async def test_invalid_value_returns_none_and_logs_warning(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await redis.hset(f"call:session:{TELEGRAM_ID}", "active_tab", "wat")  # type: ignore[misc]
        assert await session.get_active_tab(TELEGRAM_ID) is None


class TestLang:
    """The holder's UI language, so a render FOR him is in HIS language."""

    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_lang(TELEGRAM_ID, "uz")
        assert await session.get_lang(TELEGRAM_ID) == "uz"

    async def test_missing_field_defaults_to_ru(
        self, session: RedisTraineeSession
    ) -> None:
        # A session written before this field existed — one Russian repaint,
        # then his next /start fixes it (design G11).
        assert await session.get_lang(TELEGRAM_ID) == "ru"

    async def test_an_unexpected_stored_value_collapses_to_ru(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await redis.hset(f"call:session:{TELEGRAM_ID}", "lang", "klingon")  # type: ignore[misc]
        assert await session.get_lang(TELEGRAM_ID) == "ru"


class TestMainMsgId:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_main_msg_id(TELEGRAM_ID, 4242)
        assert await session.get_main_msg_id(TELEGRAM_ID) == 4242

    async def test_missing_returns_none(
        self,
        session: RedisTraineeSession,
    ) -> None:
        assert await session.get_main_msg_id(TELEGRAM_ID) is None


class TestCurrentContactId:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        assert await session.get_current_contact_id(TELEGRAM_ID) is None
        await session.save_current_contact_id(TELEGRAM_ID, 17)
        assert await session.get_current_contact_id(TELEGRAM_ID) == 17

    async def test_save_none_clears(
        self,
        session: RedisTraineeSession,
    ) -> None:
        await session.save_current_contact_id(TELEGRAM_ID, 17)
        await session.save_current_contact_id(TELEGRAM_ID, None)
        assert await session.get_current_contact_id(TELEGRAM_ID) is None


class TestAnchorMsgId:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_anchor_msg_id(TELEGRAM_ID, 12345)
        assert await session.get_anchor_msg_id(TELEGRAM_ID) == 12345

    async def test_missing_returns_none(
        self,
        session: RedisTraineeSession,
    ) -> None:
        assert await session.get_anchor_msg_id(TELEGRAM_ID) is None


class TestCleanupMsgIds:
    async def test_track_and_get_preserves_order(
        self,
        session: RedisTraineeSession,
    ) -> None:
        await session.track_cleanup_msg_id(TELEGRAM_ID, 100)
        await session.track_cleanup_msg_id(TELEGRAM_ID, 200)
        await session.track_cleanup_msg_id(TELEGRAM_ID, 300)
        assert await session.get_cleanup_msg_ids(TELEGRAM_ID) == [100, 200, 300]

    async def test_get_returns_empty_when_unset(
        self,
        session: RedisTraineeSession,
    ) -> None:
        assert await session.get_cleanup_msg_ids(TELEGRAM_ID) == []

    async def test_clear_removes_all(self, session: RedisTraineeSession) -> None:
        await session.track_cleanup_msg_id(TELEGRAM_ID, 100)
        await session.track_cleanup_msg_id(TELEGRAM_ID, 200)
        await session.clear_cleanup_msg_ids(TELEGRAM_ID)
        assert await session.get_cleanup_msg_ids(TELEGRAM_ID) == []

    async def test_different_users_isolated(
        self,
        session: RedisTraineeSession,
    ) -> None:
        await session.track_cleanup_msg_id(111, 1)
        await session.track_cleanup_msg_id(222, 2)
        assert await session.get_cleanup_msg_ids(111) == [1]
        assert await session.get_cleanup_msg_ids(222) == [2]


class TestDrainLegacyKeyboardAnchor:
    async def test_returns_value_and_deletes_field(
        self,
        session: RedisTraineeSession,
        redis: FakeRedis,
    ) -> None:
        await redis.hset(  # type: ignore[misc]
            f"call:session:{TELEGRAM_ID}",
            "keyboard_anchor_msg_id",
            "999",
        )
        first = await session.drain_legacy_keyboard_anchor(TELEGRAM_ID)
        second = await session.drain_legacy_keyboard_anchor(TELEGRAM_ID)
        assert first == 999
        assert second is None

    async def test_noop_when_field_absent(
        self,
        session: RedisTraineeSession,
    ) -> None:
        assert await session.drain_legacy_keyboard_anchor(TELEGRAM_ID) is None

    async def test_uses_atomic_pipeline(
        self,
        session: RedisTraineeSession,
        redis: FakeRedis,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        await redis.hset(  # type: ignore[misc]
            f"call:session:{TELEGRAM_ID}",
            "keyboard_anchor_msg_id",
            "888",
        )
        seen: dict[str, bool] = {"transaction": False}
        orig_pipeline = redis.pipeline

        def spy(*args: object, **kwargs: object) -> object:
            seen["transaction"] = bool(kwargs.get("transaction", False))
            return orig_pipeline(*args, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(redis, "pipeline", spy)
        await session.drain_legacy_keyboard_anchor(TELEGRAM_ID)
        assert seen["transaction"] is True


class TestAddingContact:
    async def test_defaults_to_false(self, session: RedisTraineeSession) -> None:
        assert await session.get_adding_contact(TELEGRAM_ID) is False

    async def test_save_true_then_get_true(self, session: RedisTraineeSession) -> None:
        await session.save_adding_contact(TELEGRAM_ID, True)
        assert await session.get_adding_contact(TELEGRAM_ID) is True

    async def test_save_false_clears_flag(self, session: RedisTraineeSession) -> None:
        await session.save_adding_contact(TELEGRAM_ID, True)
        await session.save_adding_contact(TELEGRAM_ID, False)
        assert await session.get_adding_contact(TELEGRAM_ID) is False

    async def test_reset_clears_flag(self, session: RedisTraineeSession) -> None:
        await session.save_adding_contact(TELEGRAM_ID, True)
        await session.reset(TELEGRAM_ID)
        assert await session.get_adding_contact(TELEGRAM_ID) is False

    async def test_users_isolated(self, session: RedisTraineeSession) -> None:
        await session.save_adding_contact(111, True)
        assert await session.get_adding_contact(111) is True
        assert await session.get_adding_contact(222) is False


class TestGetActiveTabAndCurrentContactBatched:
    async def test_both_set(self, session: RedisTraineeSession) -> None:
        await session.save_active_tab(TELEGRAM_ID, "obzvon")
        await session.save_current_contact_id(TELEGRAM_ID, 42)
        tab, contact = await session.get_active_tab_and_current_contact(TELEGRAM_ID)
        assert tab == "obzvon"
        assert contact == 42

    async def test_both_unset(self, session: RedisTraineeSession) -> None:
        tab, contact = await session.get_active_tab_and_current_contact(TELEGRAM_ID)
        assert tab is None
        assert contact is None

    async def test_invalid_tab_returns_none(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await redis.hset(f"call:session:{TELEGRAM_ID}", "active_tab", "wat")  # type: ignore[misc]
        await session.save_current_contact_id(TELEGRAM_ID, 9)
        tab, contact = await session.get_active_tab_and_current_contact(TELEGRAM_ID)
        assert tab is None
        assert contact == 9
