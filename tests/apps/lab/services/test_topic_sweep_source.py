"""LabOverdueTopicSource — maps overdue DB rows to OverdueTopic via the registry."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from hypothesis import given
from hypothesis import strategies as st

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository, OverdueTopicRow
from apps.lab.services.topic_sweep_source import LabOverdueTopicSource, send_id_from_key
from libs.topics.topic_service import OverdueTopic

KNOWN_LAB = 7
GROUP_ID = -1001234567890


def _registry() -> dict[int, LabConfig]:
    return {
        KNOWN_LAB: LabConfig(
            lab_id=KNOWN_LAB,
            name="Lab",
            group_id=GROUP_ID,
            board_topic_id=2,
        )
    }


async def test_overdue_maps_known_lab_skips_unknown() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.overdue_topics.return_value = [
        OverdueTopicRow(id=1, lab_id=KNOWN_LAB, topic_thread_id=55),
        OverdueTopicRow(id=2, lab_id=999, topic_thread_id=66),  # unknown lab
    ]
    source = LabOverdueTopicSource(repo, _registry())

    items = await source.overdue(datetime(2026, 6, 26, 12, tzinfo=UTC))

    assert items == [
        OverdueTopic(group_id=GROUP_ID, thread_id=55, key="send:1", is_deletable=True)
    ]


async def test_idle_cutoff_is_12h() -> None:
    # item 16: idle-topic TTL is 12h (not 24) — the eager-topic sweep relies on it.
    from datetime import timedelta

    repo = AsyncMock(spec=LabRepository)
    repo.overdue_topics.return_value = []
    source = LabOverdueTopicSource(repo, _registry())
    now = datetime(2026, 6, 26, 12, tzinfo=UTC)

    await source.overdue(now)

    repo.overdue_topics.assert_awaited_once_with(now - timedelta(hours=12))


def test_send_id_from_key() -> None:
    assert send_id_from_key("send:42") == 42


@given(send_id=st.integers(min_value=1, max_value=2**63 - 1))
def test_send_key_roundtrips_any_id(send_id: int) -> None:
    # The sweep writeback NULLs the row identified by `send_id_from_key`; the
    # key the source emits (`send:{id}`) MUST round-trip to the same id for
    # every possible send id, or the wrong topic is forgotten.
    assert send_id_from_key(f"send:{send_id}") == send_id
