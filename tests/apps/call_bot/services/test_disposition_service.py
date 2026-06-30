"""Unit tests for DispositionService."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from apps.call_bot.errors import PipelineEntryWriteError
from apps.call_bot.services.disposition_service import (
    _DISPOSITION_TO_STATUS,
    _PIPELINE_DISPOSITIONS,
    DispositionService,
)


@pytest.fixture
def mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.apply_disposition.return_value = 0
    repo.apply_disposition_on_conn.return_value = 0
    return repo


@pytest.fixture
def mock_pipeline() -> AsyncMock:
    p = AsyncMock()
    p.record_on_conn.return_value = 999
    return p


@pytest.fixture
def fake_pool() -> MagicMock:
    conn = AsyncMock()

    @asynccontextmanager
    async def _txn():  # type: ignore[no-untyped-def]
        yield

    conn.transaction = MagicMock(side_effect=_txn)

    pool = MagicMock()

    @asynccontextmanager
    async def _acquire():  # type: ignore[no-untyped-def]
        yield conn

    pool.acquire = MagicMock(side_effect=_acquire)
    pool._conn = conn  # expose for assertions
    return pool


@pytest.fixture
def mock_gate() -> AsyncMock:
    g = AsyncMock()
    g.recompute.return_value = False
    return g


@pytest.fixture
def service(
    mock_repo: AsyncMock,
    mock_pipeline: AsyncMock,
    fake_pool: MagicMock,
    mock_gate: AsyncMock,
) -> DispositionService:
    return DispositionService(
        repo=mock_repo, pool=fake_pool, pipeline_entry=mock_pipeline, gate=mock_gate
    )


class TestPipelineDispositions:
    async def test_wants_program_opens_txn_sets_hot_records_pipeline(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="wants_program",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        kwargs = mock_repo.apply_disposition_on_conn.call_args.kwargs
        assert kwargs["status"] == "hot"
        assert kwargs["reset_streak"] is True
        assert kwargs["increment_streak"] is False
        mock_repo.apply_disposition.assert_not_called()  # plain path NOT used
        mock_pipeline.record_on_conn.assert_awaited_once()
        prec = mock_pipeline.record_on_conn.call_args
        assert prec.kwargs["disposition"] == "wants_program"
        assert prec.kwargs["contact_id"] == 1
        assert prec.kwargs["source"] == "disposition"

    async def test_thinking_sets_warm(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="thinking",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=10,
            cause=16,
        )
        assert mock_repo.apply_disposition_on_conn.call_args.kwargs["status"] == "warm"
        mock_pipeline.record_on_conn.assert_awaited_once()

    async def test_pipeline_disposition_recomputes_owner_lock(
        self,
        service: DispositionService,
        mock_gate: AsyncMock,
    ) -> None:
        """A girl ENTERING the roster must re-lock the owner (edge m)."""
        from apps.call_bot.features.trainee.gate_recompute import (
            drain_pending_recomputes,
        )

        await service.apply_disposition(
            contact_id=1,
            disposition="wants_program",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        await drain_pending_recomputes()
        mock_gate.recompute.assert_awaited_once_with(100)

    async def test_non_pipeline_disposition_uses_plain_path(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        mock_pipeline: AsyncMock,
        mock_gate: AsyncMock,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="no_answer",
            telegram_id=100,
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=18,
        )
        mock_repo.apply_disposition.assert_awaited_once()
        mock_repo.apply_disposition_on_conn.assert_not_called()
        mock_gate.recompute.assert_not_called()  # no roster entry → no recompute
        mock_pipeline.record_on_conn.assert_not_called()

    async def test_trash_disposition_skips_pipeline(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="rejected",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=5,
            cause=16,
        )
        mock_repo.move_to_trash.assert_awaited_once()
        mock_pipeline.record_on_conn.assert_not_called()

    @pytest.mark.parametrize(
        "db_error",
        [
            asyncpg.PostgresError("boom"),  # query-level failure
            asyncpg.InterfaceError("connection lost"),  # connection-level failure
        ],
    )
    async def test_pipeline_write_failure_raises_domain_error(
        self,
        service: DispositionService,
        mock_pipeline: AsyncMock,
        mock_gate: AsyncMock,
        db_error: Exception,
    ) -> None:
        # Both query- AND connection-level failures inside the txn must wrap to
        # PipelineEntryWriteError, so the handler can surface a toast (no silent
        # failure toward the trainee).
        mock_pipeline.record_on_conn.side_effect = db_error
        with pytest.raises(PipelineEntryWriteError):
            await service.apply_disposition(
                contact_id=1,
                disposition="wants_program",
                telegram_id=100,
                unitalk_state="ANSWER",
                seconds_talk=42,
                cause=16,
            )
        # POST-COMMIT only: a rolled-back roster write must NOT trigger a
        # recompute (would lock against state that never persisted).
        mock_gate.recompute.assert_not_called()


class TestPipelineDispositionMappingDriftLock:
    def test_every_pipeline_disposition_has_a_status_mapping(self) -> None:
        # `_apply_pipeline_disposition` indexes `_DISPOSITION_TO_STATUS[disp]`
        # directly for every disp that passes the `_PIPELINE_DISPOSITIONS` gate.
        # If a future phase adds a hot/warm disposition to the gate frozensets
        # without a mapping entry, that index raises KeyError at runtime. This
        # lock fails loudly the moment the two encodings drift apart.
        missing = _PIPELINE_DISPOSITIONS - _DISPOSITION_TO_STATUS.keys()
        assert not missing, f"pipeline dispositions without a status mapping: {missing}"


class TestApplyDisposition:
    async def test_trash_calls_move_to_trash(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="rejected",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        mock_repo.move_to_trash.assert_called_once_with(
            1,
            trash_reason="rejected",
            trashed_by=100,
        )
        mock_repo.apply_disposition.assert_not_called()

    async def test_no_answer_increments_streak(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="no_answer",
            telegram_id=100,
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=16,
        )
        kwargs = mock_repo.apply_disposition.call_args.kwargs
        assert kwargs["increment_streak"] is True
        assert kwargs["reset_streak"] is False
        assert kwargs["status"] == "called"

    async def test_blocked_sets_blocked_status(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="blocked",
            telegram_id=100,
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["status"] == "blocked"

    async def test_not_talked_resets_streak(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="not_talked",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=5,
            cause=16,
        )
        kwargs = mock_repo.apply_disposition.call_args.kwargs
        assert kwargs["reset_streak"] is True
        assert kwargs["status"] == "called"

    @pytest.mark.parametrize(
        "disposition", ["rejected", "wrong_gender", "not_exists", "wrong_number"]
    )
    async def test_all_trash_dispositions_call_move_to_trash(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        disposition: str,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition=disposition,
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        mock_repo.move_to_trash.assert_called_once()
        mock_repo.apply_disposition.assert_not_called()

    @pytest.mark.parametrize(
        "disposition", ["no_answer", "busy", "phone_off", "unavailable"]
    )
    async def test_all_streak_dispositions_increment(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        disposition: str,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition=disposition,
            telegram_id=100,
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["increment_streak"] is True
