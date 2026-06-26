"""LabOverdueTopicSource — maps overdue DB rows to OverdueTopic via the registry."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from libs.lab_registry import LabConfig
from libs.services.topic_service import OverdueTopic
from lab.repositories.lab_repo import LabRepository, OverdueTopicRow
from lab.services.topic_sweep_source import LabOverdueTopicSource, send_id_from_key

KNOWN_LAB = 7
GROUP_ID = -1001234567890


def _registry() -> dict[int, LabConfig]:
    return {
        KNOWN_LAB: LabConfig(
            lab_id=KNOWN_LAB,
            name="Lab",
            group_id=GROUP_ID,
            board_topic_id=2,
            panel="surrogate",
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


def test_send_id_from_key() -> None:
    assert send_id_from_key("send:42") == 42
