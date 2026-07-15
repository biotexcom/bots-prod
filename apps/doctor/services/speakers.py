"""Speaker attribution for a doctor group (ф5 §4.18-A1).

A doctor's group is a room with several people in it — the doctor, his nurse,
sometimes the главврач, sometimes a manager. The brain reads one flat stream of
lines, so every line arrives prefixed with WHO said it and in WHICH role, taken
from the registry. That prefix is what lets the brain know a nurse's «можно
брать» is not a verdict while the doctor's bare «Ок» is.

The role set is closed: врач · главврач · медсестра · менеджер. Rights are a
separate question (`verdict_rights`) — a manager is a legal speaker here and
still cannot decide anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from apps.doctor.config import DoctorRegistry
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.core.timezone import now_tashkent
from libs.repositories.protocols import ManagerAuthChecker


@dataclass(frozen=True, slots=True)
class Speaker:
    """Who wrote a line, as the brain will read it."""

    name: str
    role_ru: str  # closed set: "врач" | "главврач" | "медсестра" | "менеджер"


async def resolve_speaker(
    registry: DoctorRegistry,
    repo: DoctorRegistryRepository,
    checker: ManagerAuthChecker,
    *,
    tg_group_id: int,
    group_db_id: int,
    telegram_id: int,
) -> Speaker | None:
    """Registry first (duty rows), then the nurses table, then an active manager
    (the owner writes in both doctor groups — a named writer, never a decider).
    None = a stranger; the group guard already blocked them, so this is defence
    in depth rather than a live path."""
    row = registry.duty_row_for(tg_group_id=tg_group_id, telegram_id=telegram_id)
    if row is not None:
        role = "главврач" if row.duty is DoctorDutyKind.VERDICT_OVERRIDE else "врач"
        return Speaker(name=row.doctor_full_name, role_ru=role)

    nurse = await repo.nurse_name(group_db_id=group_db_id, telegram_id=telegram_id)
    if nurse is not None:
        return Speaker(name=nurse, role_ru="медсестра")

    manager = await checker.get_by_telegram_id(telegram_id)
    if manager is not None and manager.is_active:
        return Speaker(name=manager.pseudonym, role_ru="менеджер")
    return None


def speaker_prefix(
    speaker: Speaker,
    text: str,
    *,
    message_id: int | None = None,
    stamp: str | None = None,
) -> str:
    """`[HH:MM #id] Имя (роль): текст` when `message_id` is given (the batched
    group format — the #id lets the brain cite the authorizing line), the ф5
    `[HH:MM] …` shape otherwise. `stamp` (a `TopicLine.ts` ISO string) overrides
    the live clock — a batch may run seconds after its lines were enqueued, so
    the time shown is each line's OWN enqueue time (Tashkent)."""
    when = datetime.fromisoformat(stamp) if stamp else now_tashkent()
    hhmm = when.strftime("%H:%M")
    tag = f"[{hhmm} #{message_id}]" if message_id is not None else f"[{hhmm}]"
    return f"{tag} {speaker.name} ({speaker.role_ru}): {text}"
