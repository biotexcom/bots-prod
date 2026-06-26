"""Lab registry assembled from `.env` (decision §5). A real lab is a config row
in `.env` (`LAB__*`) plus an enrolled `laboratory` operator manager — no schema
change. An unbound lab (`LAB__GROUP_ID=0`) yields an empty registry, so the lab
router matches no chats and the bot runs untouched."""

from __future__ import annotations

from libs.config import Settings
from libs.lab_registry import LabConfig

type LabRegistry = dict[int, LabConfig]


def build_lab_registry(settings: Settings) -> LabRegistry:
    binding = settings.lab
    if binding.group_id == 0:
        return {}
    return {
        binding.lab_id: LabConfig(
            lab_id=binding.lab_id,
            name=binding.name,
            group_id=binding.group_id,
            board_topic_id=binding.board_topic_id,
            panel=binding.panel,
        )
    }
