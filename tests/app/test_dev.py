"""Tests for call_bot.app.dev — dev lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.app.dev import DevState, _build_manager_seeds, dev_on_startup
from call_bot.services.dev_load import ManagerSeed


class TestBuildManagerSeeds:
    def test_both_ids_configured(self) -> None:
        settings = MagicMock(owner_telegram_id=111, trainee_telegram_id=222)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 2
        assert seeds[0] == ManagerSeed(telegram_id=111, name="Owner", role="owner")
        assert seeds[1] == ManagerSeed(telegram_id=222, name="Trainee", role="trainee")

    def test_owner_only(self) -> None:
        settings = MagicMock(owner_telegram_id=111, trainee_telegram_id=None)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 1
        assert seeds[0].role == "owner"

    def test_no_ids(self) -> None:
        settings = MagicMock(owner_telegram_id=None, trainee_telegram_id=None)
        seeds = _build_manager_seeds(settings)
        assert seeds == []

    def test_trainee_only(self) -> None:
        settings = MagicMock(owner_telegram_id=None, trainee_telegram_id=333)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 1
        assert seeds[0].role == "trainee"


class TestDevState:
    def test_frozen(self) -> None:
        state = DevState(bootstrap=None, seeds=[])
        with pytest.raises(AttributeError):
            state.bootstrap = MagicMock()  # type: ignore[misc]

    def test_slots(self) -> None:
        assert hasattr(DevState, "__slots__")


class TestDevOnStartup:
    @pytest.mark.asyncio
    async def test_no_seeds_no_flush(self) -> None:
        settings = MagicMock(
            owner_telegram_id=None,
            trainee_telegram_id=None,
            ngrok_auth_token=None,
        )
        storage = MagicMock()
        container = AsyncMock()

        state = await dev_on_startup(
            bot=AsyncMock(), container=container, storage=storage, settings=settings
        )

        assert state.bootstrap is None
        assert state.seeds == []
        storage.redis.flushdb.assert_not_called()

    @pytest.mark.asyncio
    async def test_with_seeds_flushes_and_seeds(self) -> None:
        settings = MagicMock(
            owner_telegram_id=111,
            trainee_telegram_id=None,
            ngrok_auth_token=None,
        )
        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        bootstrap_mock = AsyncMock()
        container = AsyncMock()
        container.get.return_value = bootstrap_mock

        state = await dev_on_startup(
            bot=AsyncMock(), container=container, storage=storage, settings=settings
        )

        storage.redis.flushdb.assert_awaited_once()
        bootstrap_mock.seed_managers.assert_awaited_once()
        assert state.bootstrap is bootstrap_mock
        assert len(state.seeds) == 1

    @pytest.mark.asyncio
    async def test_starts_ngrok_when_configured(self) -> None:
        settings = MagicMock(
            owner_telegram_id=None,
            trainee_telegram_id=None,
            ngrok_auth_token="tok",
            webhook_port=8080,
            ngrok_domain="test.ngrok.dev",
        )

        with patch("call_bot.app.dev.start_tunnel") as mock_tunnel:
            await dev_on_startup(
                bot=AsyncMock(),
                container=AsyncMock(),
                storage=MagicMock(),
                settings=settings,
            )

        mock_tunnel.assert_called_once_with(
            port=8080, auth_token="tok", domain="test.ngrok.dev"
        )
