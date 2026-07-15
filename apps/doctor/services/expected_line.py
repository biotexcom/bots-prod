"""The doctor ОЖИДАЕТСЯ line (ф6 §4.11): a one-line «what we're waiting for»
summary appended to the verdict STATE — the current round/kind, a tapped-but-
unconfirmed verdict type, the girl's remaining doctor-plan steps, else «ждём
вердикт». Pure; empty inputs → "" (the caller omits the line)."""

from __future__ import annotations

from apps.doctor.models.snapshot import DoctorCaseSnapshot, latest_round


def build_expected_line(
    *,
    snapshot: DoctorCaseSnapshot,
    plan_remaining_ru: tuple[str, ...] = (),
) -> str:
    """Compose the doctor ОЖИДАЕТСЯ line from the round/kind, a tapped-but-
    unconfirmed verdict type, and the remaining plan steps (else «ждём вердикт»)."""
    latest = latest_round(snapshot)
    parts: list[str] = []
    if latest is not None:
        parts.append(f"раунд {latest.no} ({latest.kind.value})")

    pending: list[str] = []
    if latest is not None and latest.chosen_kind is not None:
        pending.append("выбран тип — ждём подтверждения основания")
    if plan_remaining_ru:
        pending.append("по плану ещё: " + " · ".join(plan_remaining_ru))
    if not pending and latest is not None:
        pending.append("ждём вердикт")
    parts.extend(pending)

    if not parts:
        return ""
    return "ОЖИДАЕТСЯ: " + " · ".join(parts)
