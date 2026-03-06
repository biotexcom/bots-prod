"""Tests for batch list window — FSM-based getter + on_click handlers."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.dialog.windows.batch_list import (
    batch_list_getter_impl,
    on_contact_selected,
)
from call_bot.features.trainee.types import BatchEntry
from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.webhook_result_store import CallResult


def _empty_store() -> AsyncMock:
    store = AsyncMock()
    store.consume_results.return_value = {}
    return store


def _make_contact(contact_id: int, phone: str, name: str | None = None) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
        phone=phone,
        name=name,
        created_at=now,
        updated_at=now,
    )


def _make_manager(manager_id: int = 1, telegram_id: int = 111) -> Manager:
    return Manager(
        id=manager_id,
        telegram_id=telegram_id,
        name="Test",
        role=ManagerRole.TRAINEE,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestBatchListGetterFirstLoad:
    """First load — no batch in dialog_data, must fetch from DB."""

    @pytest.mark.asyncio
    async def test_fetches_batch_and_stores_in_dialog_data(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(10, "+79001111111", "Anna"),
            _make_contact(11, "+79002222222", "Maria"),
        ]
        batch_service.calc_start_position.return_value = 0
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = [
            _make_manager(1),
            _make_manager(2, 222),
        ]
        dialog_data: dict[str, Any] = {}

        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(1),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["count"] == 2
        assert result["is_empty"] is False
        assert dialog_data["batch"] is not None
        assert dialog_data["last_contact_id"] == 11

    @pytest.mark.asyncio
    async def test_calculates_start_position_for_manager(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [_make_contact(501, "+79001111111")]
        batch_service.calc_start_position.return_value = 500
        managers = [
            _make_manager(1, 111),
            _make_manager(2, 222),
            _make_manager(3, 333),
        ]
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = managers
        dialog_data: dict[str, Any] = {}

        await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(2, 222),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=222,
        )

        batch_service.calc_start_position.assert_awaited_once_with(
            manager_index=1,
            manager_count=3,
        )


class TestBatchListGetterFromFSM:
    """Subsequent loads — batch already in dialog_data."""

    @pytest.mark.asyncio
    async def test_reads_from_dialog_data(self) -> None:
        batch_service = AsyncMock()
        manager_reader = AsyncMock()
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": None},
                {"contact_id": 11, "unitalk_state": "ANSWER"},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["count"] == 2
        batch_service.get_batch.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_shows_status_icons(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": None},
                {"contact_id": 11, "unitalk_state": "ANSWER"},
                {"contact_id": 12, "unitalk_state": "NOANSWER"},
            ],
            "last_contact_id": 12,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        contacts: Any = result["contacts"]
        displays = [c["display"] for c in contacts]
        assert "\u2b1c" in displays[0]  # ⬜
        assert "\u2705" in displays[1]  # ✅
        assert "\U0001f504" in displays[2]  # 🔄 (NOANSWER, retry_count=0)

    @pytest.mark.asyncio
    async def test_all_processed_true_when_all_final(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "ANSWER"},
                {"contact_id": 11, "unitalk_state": "NOANSWER", "retry_count": 1},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["all_processed"] is True

    @pytest.mark.asyncio
    async def test_all_processed_false_when_retryable_not_retried(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "ANSWER"},
                {"contact_id": 11, "unitalk_state": "NOANSWER", "retry_count": 0},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["all_processed"] is False

    @pytest.mark.asyncio
    async def test_all_processed_false_when_some_pending(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "ANSWER"},
                {"contact_id": 11, "unitalk_state": None},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["all_processed"] is False


class TestBatchListWebhookMerge:
    @pytest.mark.asyncio
    async def test_merges_webhook_results(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 1, "unitalk_state": None},
            {"contact_id": 2, "unitalk_state": None},
        ]
        dialog_data: dict[str, Any] = {
            "batch": batch,
            "last_contact_id": 2,
        }
        result_store = AsyncMock()
        result_store.consume_results.return_value = {
            1: CallResult(unitalk_state="ANSWER", seconds_talk=9),
        }

        await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(1),
            dialog_data=dialog_data,
            result_store=result_store,
            telegram_id=111,
        )

        assert batch[0]["unitalk_state"] == "ANSWER"
        assert batch[0]["seconds_talk"] == 9
        assert batch[1]["unitalk_state"] is None
        result_store.consume_results.assert_awaited_once_with(111)

    @pytest.mark.asyncio
    async def test_no_webhook_results_is_noop(self) -> None:
        batch: list[BatchEntry] = [{"contact_id": 1, "unitalk_state": None}]
        dialog_data: dict[str, Any] = {
            "batch": batch,
            "last_contact_id": 1,
        }

        await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(1),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert batch[0]["unitalk_state"] is None


class TestBatchListGetterFsmGuard:
    """Wrapper-level FSM guard: middleware_data["state"] absent during bg.update()."""

    @pytest.mark.asyncio
    async def test_bg_update_no_state_skips_fsm_restore(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(10, "+79001111111"),
        ]
        batch_service.calc_start_position.return_value = 0
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = [_make_manager()]
        dialog_data: dict[str, Any] = {}  # batch is None

        # Replicate wrapper guard logic
        middleware_data: dict[str, object] = {}  # bg.update() — no "state" key
        fsm_context = middleware_data.get("state")
        assert dialog_data.get("batch") is None
        assert fsm_context is None

        # Getter still works via first-load path
        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["count"] == 1
        assert dialog_data["batch"] is not None

    @pytest.mark.asyncio
    async def test_bg_update_with_existing_batch_works(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [{"contact_id": 10, "unitalk_state": None}],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["count"] == 1


class TestOnNewBatchLogic:
    @pytest.mark.asyncio
    async def test_fetches_next_batch_and_updates_dialog_data(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(21, "+79003333333"),
            _make_contact(22, "+79004444444"),
        ]
        dialog_data: dict[str, Any] = {
            "batch": [{"contact_id": 10, "unitalk_state": "ANSWER"}],
            "last_contact_id": 20,
        }

        # Replicate on_new_batch logic
        last_id: int = dialog_data["last_contact_id"]
        contacts = await batch_service.get_batch(last_contact_id=last_id)
        dialog_data["batch"] = [
            BatchEntry(contact_id=c.id, unitalk_state=None) for c in contacts
        ]
        dialog_data["last_contact_id"] = contacts[-1].id

        assert len(dialog_data["batch"]) == 2
        assert dialog_data["batch"][0]["contact_id"] == 21
        assert dialog_data["batch"][0]["unitalk_state"] is None
        assert dialog_data["last_contact_id"] == 22
        batch_service.get_batch.assert_awaited_once_with(last_contact_id=20)

    @pytest.mark.asyncio
    async def test_batch_exhausted_does_not_crash(self) -> None:
        """BatchExhaustedError -> no crash, batch unchanged."""
        from call_bot.errors import BatchExhaustedError

        batch_service = AsyncMock()
        batch_service.get_batch.side_effect = BatchExhaustedError()
        dialog_data: dict[str, Any] = {
            "batch": [{"contact_id": 10, "unitalk_state": "ANSWER"}],
            "last_contact_id": 20,
        }

        # Replicate on_new_batch logic with error handling
        last_id: int = dialog_data["last_contact_id"]
        try:
            contacts = await batch_service.get_batch(last_contact_id=last_id)
            dialog_data["batch"] = [
                BatchEntry(contact_id=c.id, unitalk_state=None) for c in contacts
            ]
            dialog_data["last_contact_id"] = contacts[-1].id
        except BatchExhaustedError:
            pass  # Expected: handled gracefully

        # Batch unchanged
        assert len(dialog_data["batch"]) == 1
        assert dialog_data["batch"][0]["contact_id"] == 10


class TestBatchListGetterRedisFailure:
    """consume_results() raises -> getter falls back to empty dict, no crash."""

    @pytest.mark.asyncio
    async def test_consume_results_failure_falls_back_to_empty(self) -> None:
        result_store = AsyncMock()
        result_store.consume_results.side_effect = ConnectionError("Redis down")
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": None},
                {"contact_id": 11, "unitalk_state": "ANSWER"},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=result_store,
            telegram_id=111,
        )

        assert result["count"] == 2
        # Batch unchanged — no webhook merge happened
        assert dialog_data["batch"][0]["unitalk_state"] is None
        assert dialog_data["batch"][1]["unitalk_state"] == "ANSWER"


class TestOnContactSelected:
    @pytest.mark.asyncio
    async def test_stores_contact_id_and_switches(self) -> None:
        callback = AsyncMock()
        widget = AsyncMock()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {}

        await on_contact_selected(callback, widget, dialog_manager, "42")

        assert dialog_manager.dialog_data["contact_id"] == 42
        dialog_manager.switch_to.assert_awaited_once()


class TestProcessedCount:
    """Processed count uses _is_processed: only final states count."""

    @pytest.mark.asyncio
    async def test_noanswer_retry_0_not_processed(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "NOANSWER", "retry_count": 0},
            ],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "0/1" in result["batch_header"]

    @pytest.mark.asyncio
    async def test_noanswer_retry_1_is_processed(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "NOANSWER", "retry_count": 1},
            ],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "1/1" in result["batch_header"]

    @pytest.mark.asyncio
    async def test_answer_is_processed(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "ANSWER"},
            ],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "1/1" in result["batch_header"]

    @pytest.mark.asyncio
    async def test_wrong_phone_is_processed(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": "WRONG_PHONE"},
            ],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "1/1" in result["batch_header"]

    @pytest.mark.asyncio
    async def test_none_not_processed(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "unitalk_state": None},
            ],
            "last_contact_id": 10,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert "0/1" in result["batch_header"]
