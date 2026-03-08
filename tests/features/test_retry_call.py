"""Tests for retry call handler."""

from call_bot.features.trainee.dialog.windows.contact_card_actions import on_retry_impl
from call_bot.features.trainee.types import BatchEntry


class TestOnRetryImpl:
    def test_resets_batch_entry(self) -> None:
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": "BUSY",
                "call_initiated_at": 1234.0,
                "retry_count": 0,
            },
        ]
        on_retry_impl(batch=batch, contact_id=42)

        entry = batch[0]
        assert entry["unitalk_state"] is None
        assert "call_initiated_at" not in entry
        assert "seconds_talk" not in entry
        assert entry["retry_count"] == 1

    def test_increments_retry_count(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "NOANSWER", "retry_count": 1},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["retry_count"] == 2

    def test_does_not_affect_other_entries(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 41, "unitalk_state": "ANSWER"},
            {"contact_id": 42, "unitalk_state": "FAIL", "retry_count": 0},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["unitalk_state"] == "ANSWER"
        assert batch[1]["unitalk_state"] is None

    def test_default_retry_count(self) -> None:
        """Entry without retry_count starts at 0 and increments to 1."""
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY"},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["retry_count"] == 1
