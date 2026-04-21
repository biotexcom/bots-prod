"""Unit tests for DispositionService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.services.disposition_service import DispositionService
from potential.errors import TopicCreationError


@pytest.fixture
def mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.apply_disposition.return_value = 0
    return repo


@pytest.fixture
def mock_potential_topic() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(
    mock_repo: AsyncMock, mock_potential_topic: AsyncMock,
) -> DispositionService:
    return DispositionService(
        repo=mock_repo, potential_topic=mock_potential_topic,
    )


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

    async def test_wants_program_sets_hot(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="wants_program",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        mock_repo.apply_disposition.assert_called_once()
        kwargs = mock_repo.apply_disposition.call_args.kwargs
        assert kwargs["status"] == "hot"
        assert kwargs["reset_streak"] is True
        assert kwargs["increment_streak"] is False

    async def test_thinking_sets_warm(
        self, service: DispositionService, mock_repo: AsyncMock
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="thinking",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["status"] == "warm"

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


class TestPotentialTopicEnsure:
    """Phase S1b: pipeline dispositions trigger ensure_potential_topic."""

    @pytest.mark.parametrize(
        "disposition", ["wants_program", "thinking", "manually_added"],
    )
    async def test_pipeline_dispositions_ensure_topic(
        self,
        service: DispositionService,
        mock_potential_topic: AsyncMock,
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
        mock_potential_topic.ensure_potential_topic.assert_awaited_once_with(100)

    @pytest.mark.parametrize(
        "disposition", ["no_answer", "busy", "phone_off", "unavailable"],
    )
    async def test_non_pipeline_dispositions_do_not_ensure(
        self,
        service: DispositionService,
        mock_potential_topic: AsyncMock,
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
        mock_potential_topic.ensure_potential_topic.assert_not_called()

    async def test_trash_disposition_skips_topic_ensure(
        self,
        service: DispositionService,
        mock_potential_topic: AsyncMock,
    ) -> None:
        await service.apply_disposition(
            contact_id=1,
            disposition="rejected",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        mock_potential_topic.ensure_potential_topic.assert_not_called()

    async def test_topic_creation_error_is_swallowed(
        self,
        service: DispositionService,
        mock_repo: AsyncMock,
        mock_potential_topic: AsyncMock,
    ) -> None:
        mock_potential_topic.ensure_potential_topic.side_effect = TopicCreationError(
            "quota",
        )
        # Must not raise — disposition is persisted, topic create is best-effort.
        await service.apply_disposition(
            contact_id=1,
            disposition="wants_program",
            telegram_id=100,
            unitalk_state="ANSWER",
            seconds_talk=42,
            cause=16,
        )
        mock_repo.apply_disposition.assert_called_once()
