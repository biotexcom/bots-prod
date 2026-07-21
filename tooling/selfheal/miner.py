"""Mine one Claude Code session record (JSONL) into a metrics row set.

Adapted from the proven `others/retro_speed_mine.py` --stats pass: tokens are
summed over assistant records, and the STAGE is attributed from the dev-* skill
the session invoked via the Skill tool. Malformed lines are skipped (a record
file is an append log — a torn last line is normal); an unreadable file, or
one whose records carry no assistant `output_tokens`, yields None.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TextIO

STAGE_SKILLS = {
    "dev-design": "Design",
    "dev-plan": "Plan",
    "dev-execute": "Execute",
    "dev-post-work": "Post-work",
}
_OTHER_STAGE = "other"


@dataclass(frozen=True, slots=True)
class SessionStats:
    """What one session record yields: work produced, context weight, skills."""

    session_id: str
    stage: str
    output_tokens: int
    fresh_input_tokens: int
    started_at: datetime | None
    ended_at: datetime | None
    skill_runs: tuple[tuple[str, int], ...]

    @property
    def wall_seconds(self) -> float | None:
        """Session span in seconds; None when no record carried a timestamp."""
        if self.started_at is None or self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds()


def _parse_timestamp(raw: object) -> datetime | None:
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _usage_tokens(record: dict[str, object]) -> tuple[int, int]:
    """(output, fresh-input) tokens of one record; zeros for non-assistants."""
    if record.get("type") != "assistant":
        return 0, 0
    message = record.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        usage = {}
    fresh = (usage.get("input_tokens", 0) or 0) + (
        usage.get("cache_creation_input_tokens", 0) or 0
    )
    return usage.get("output_tokens", 0) or 0, fresh


def _skill_names(record: dict[str, object]) -> Iterator[str]:
    """Every skill invoked by the Skill tool inside one record."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return
    for block in content:
        if (
            isinstance(block, dict)
            and block.get("type") == "tool_use"
            and block.get("name") == "Skill"
        ):
            skill_input = block.get("input")
            yield (
                skill_input.get("skill", "?") if isinstance(skill_input, dict) else "?"
            )


def _iter_records(handle: TextIO) -> Iterator[dict[str, object]]:
    """Yield every well-formed record; torn/foreign lines are skipped."""
    for line in handle:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            yield record


def mine_session(path: Path) -> SessionStats | None:
    """Read one session record; None when unreadable or it produced nothing."""
    output_tokens = 0
    fresh_input_tokens = 0
    stage = _OTHER_STAGE
    skill_runs: Counter[str] = Counter()
    stamps: list[datetime] = []
    # Only the OPEN is guarded: an unreadable/absent record file is a normal
    # skip. An OSError raised mid-read is a real disk fault and must surface.
    try:
        handle = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return None
    with handle:
        for record in _iter_records(handle):
            stamp = _parse_timestamp(record.get("timestamp"))
            if stamp is not None:
                stamps.append(stamp)
            produced, consumed = _usage_tokens(record)
            output_tokens += produced
            fresh_input_tokens += consumed
            for name in _skill_names(record):
                skill_runs[name] += 1
                stage = STAGE_SKILLS.get(name, stage)
    if not output_tokens:
        return None
    return SessionStats(
        session_id=path.stem,
        stage=stage,
        output_tokens=output_tokens,
        fresh_input_tokens=fresh_input_tokens,
        started_at=min(stamps) if stamps else None,
        ended_at=max(stamps) if stamps else None,
        skill_runs=tuple(sorted(skill_runs.items())),
    )
