"""Tests for DevLoadService — seed managers + cleanup."""

from unittest.mock import AsyncMock, call

import pytest

from call_bot.repositories.protocols import (
    ContactBulkDeleter,
    ManagerBulkDeleter,
    ManagerBulkWriter,
)
from call_bot.services.dev_load import DevLoadService, ManagerSeed


def _make_service() -> tuple[DevLoadService, AsyncMock, AsyncMock, AsyncMock]:
    writer = AsyncMock(spec=ManagerBulkWriter)
    deleter = AsyncMock(spec=ManagerBulkDeleter)
    contact_deleter = AsyncMock(spec=ContactBulkDeleter)
    service = DevLoadService(
        manager_writer=writer,
        manager_deleter=deleter,
        contact_deleter=contact_deleter,
    )
    return service, writer, deleter, contact_deleter


class TestSeedManagers:
    @pytest.mark.asyncio
    async def test_upserts_each_manager(self) -> None:
        service, writer, _, _ = _make_service()
        seeds = [
            ManagerSeed(telegram_id=111, name="A", role="trainee"),
            ManagerSeed(telegram_id=222, name="B", role="owner"),
        ]

        await service.seed_managers(seeds)

        assert writer.upsert.call_count == 2

    @pytest.mark.asyncio
    async def test_upsert_row_contains_required_fields(self) -> None:
        service, writer, _, _ = _make_service()
        seed = ManagerSeed(telegram_id=111, name="A", role="trainee")

        await service.seed_managers([seed])

        row = writer.upsert.call_args[0][0]
        assert row["telegram_id"] == 111
        assert row["name"] == "A"
        assert row["role"] == "trainee"
        assert row["is_active"] is True

    @pytest.mark.asyncio
    async def test_includes_sip_line_when_present(self) -> None:
        service, writer, _, _ = _make_service()
        seed = ManagerSeed(
            telegram_id=111, name="A", role="trainee", sip_line="10001"
        )

        await service.seed_managers([seed])

        row = writer.upsert.call_args[0][0]
        assert row["sip_line"] == "10001"

    @pytest.mark.asyncio
    async def test_excludes_sip_line_when_none(self) -> None:
        service, writer, _, _ = _make_service()
        seed = ManagerSeed(telegram_id=111, name="A", role="trainee")

        await service.seed_managers([seed])

        row = writer.upsert.call_args[0][0]
        assert "sip_line" not in row

    @pytest.mark.asyncio
    async def test_tracks_seeded_telegram_ids(self) -> None:
        service, _, deleter, _ = _make_service()
        seeds = [
            ManagerSeed(telegram_id=111, name="A", role="trainee"),
            ManagerSeed(telegram_id=222, name="B", role="owner"),
        ]

        await service.seed_managers(seeds)
        await service.cleanup()

        deleter.delete_by_telegram_ids.assert_called_once_with([111, 222])

    @pytest.mark.asyncio
    async def test_empty_seeds_no_upsert(self) -> None:
        service, writer, _, _ = _make_service()

        await service.seed_managers([])

        writer.upsert.assert_not_called()


class TestCleanup:
    @pytest.mark.asyncio
    async def test_deletes_seeded_managers_and_contacts(self) -> None:
        service, _, deleter, contact_deleter = _make_service()
        await service.seed_managers(
            [ManagerSeed(telegram_id=111, name="A", role="trainee")]
        )

        await service.cleanup()

        deleter.delete_by_telegram_ids.assert_called_once_with([111])
        contact_deleter.delete_all.assert_called_once()

    @pytest.mark.asyncio
    async def test_skips_manager_delete_when_no_seeds(self) -> None:
        service, _, deleter, contact_deleter = _make_service()

        await service.cleanup()

        deleter.delete_by_telegram_ids.assert_not_called()
        contact_deleter.delete_all.assert_called_once()

    @pytest.mark.asyncio
    async def test_clears_seeded_ids_after_cleanup(self) -> None:
        service, _, deleter, _ = _make_service()
        await service.seed_managers(
            [ManagerSeed(telegram_id=111, name="A", role="trainee")]
        )

        await service.cleanup()
        await service.cleanup()

        # Second cleanup should not delete managers again
        deleter.delete_by_telegram_ids.assert_called_once()


class TestManagerSeed:
    def test_frozen(self) -> None:
        seed = ManagerSeed(telegram_id=1, name="A", role="trainee")
        with pytest.raises(AttributeError):
            seed.name = "B"  # type: ignore[misc]

    def test_sip_line_default_none(self) -> None:
        seed = ManagerSeed(telegram_id=1, name="A", role="trainee")
        assert seed.sip_line is None
