"""Lab registry assembled from `.env` (decision §5). A real lab is a config row
in `.env` (`LAB__*`) plus an enrolled `laboratory` operator manager — no schema
change. An unbound lab (`LAB__GROUP_ID=0`) yields an empty registry, so the lab
router matches no chats and the bot runs untouched."""

from __future__ import annotations

from libs.core.config import Settings
from libs.core.lab_registry import LabConfig

type LabRegistry = dict[int, LabConfig]


def build_lab_registry(settings: Settings) -> LabRegistry:
    binding = settings.lab
    if binding.group_id == 0:
        return {}
    # A bound lab needs the ids that actually route + render — a half-filled
    # `.env` (e.g. group set but board topic left 0) must fail fast at boot, not
    # silently post cards into the General topic. (`operator_telegram_id` is NOT
    # required: the operator is the enrolled `laboratory` Manager row, not config.)
    missing = [
        field for field in ("lab_id", "board_topic_id") if getattr(binding, field) == 0
    ]
    if missing:
        raise ValueError(
            f"LAB__ binding is partial (group_id set but {', '.join(missing)} "
            f"still 0) — fill every LAB__ id or unset LAB__GROUP_ID."
        )
    return {
        binding.lab_id: LabConfig(
            lab_id=binding.lab_id,
            name=binding.name,
            group_id=binding.group_id,
            board_topic_id=binding.board_topic_id,
            panel=binding.panel,
        )
    }
