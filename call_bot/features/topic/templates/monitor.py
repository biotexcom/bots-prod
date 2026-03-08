"""Monitor templates — poller status display."""

import time
from dataclasses import dataclass

from call_bot.common.active_pollers import PollerInfo


@dataclass(frozen=True, slots=True)
class MonitorTemplates:
    """Poller monitoring texts (topic only, Russian)."""

    @staticmethod
    def no_active_pollers() -> str:
        return "Нет активных поллеров"

    @staticmethod
    def poller_list(pollers: dict[int, PollerInfo]) -> str:
        """Format active pollers for display."""
        now = time.monotonic()
        lines: list[str] = [f"📡 Активные поллеры ({len(pollers)}):"]
        for contact_id, info in pollers.items():
            elapsed = int(now - info.started_at)
            minutes, seconds = divmod(elapsed, 60)
            lines.append(
                f"• contact={contact_id}"
                f" | tg={info.telegram_id}"
                f" | {minutes}m {seconds}s"
            )
        return "\n".join(lines)

    @staticmethod
    def btn_pollers() -> str:
        return "📡 Поллеры"
