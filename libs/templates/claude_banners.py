"""Shared Claude infra banner templates — errors and status."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import structlog

from libs.i18n import _t

logger = structlog.get_logger(__name__)

type ErrorCategory = Literal[
    "server_overloaded",
    "timeout",
    "rate_limit",
    "credit_limit",
    "auth",
    "unknown",
]
type ErrorSeverity = Literal["transient", "serious"]

# Single source of truth for category → routing severity (design §5). Deriving
# `severity` from this map (not hand-pairing it at each construction site) makes
# an illegal pairing — e.g. auth → transient, which would hide a serious failure
# from the error topic — unrepresentable.
_SEVERITY: dict[ErrorCategory, ErrorSeverity] = {
    "server_overloaded": "transient",
    "rate_limit": "transient",
    "timeout": "serious",
    "credit_limit": "serious",
    "auth": "serious",
    "unknown": "serious",
}


@dataclass(frozen=True, slots=True)
class ClassifiedError:
    """Result of classifying a Claude-process error.

    `severity` drives routing: transient → logger.warning (banner only, NO
    error topic); serious → logger.error (→ Telegram error topic). Build via
    `of()` so severity is always derived from `category` and cannot drift.
    """

    text: str
    category: ErrorCategory
    severity: ErrorSeverity

    def __post_init__(self) -> None:
        # Structural guarantee, not convention: a hand-built pairing that
        # disagrees with _SEVERITY (e.g. auth → transient, hiding a serious
        # failure from the error topic) must fail at construction.
        if self.severity != _SEVERITY[self.category]:
            raise ValueError(
                f"severity {self.severity!r} contradicts _SEVERITY for "
                f"category {self.category!r} — build via ClassifiedError.of()"
            )

    @classmethod
    def of(cls, text: str, category: ErrorCategory) -> ClassifiedError:
        return cls(text=text, category=category, severity=_SEVERITY[category])

    def banner_or(self, fallback: str) -> str:
        """The user banner: the category's shared text, or `fallback` when the
        error is unclassified (the surface's own «could not …» wording)."""
        return fallback if self.category == "unknown" else self.text


def log_claude_error(classified: ClassifiedError, event: str, **fields: object) -> None:
    """Severity-routed logging (design §5): serious → logger.error (→ Telegram
    error topic), transient → logger.warning (banner only). One helper so the
    routing rule cannot drift across the three Claude surfaces."""
    log = logger.error if classified.severity == "serious" else logger.warning
    log(event, category=classified.category, severity=classified.severity, **fields)


@dataclass(frozen=True, slots=True)
class ClaudeBannerTemplates:
    @staticmethod
    def error_server() -> str:
        return _t(
            ru="⚠️ Сервер временно недоступен.\nПопробуйте через пару минут.",
            uz=(
                "⚠️ Server vaqtincha ishlamayapti.\n"
                "Bir necha daqiqadan keyin urinib ko'ring."
            ),
        )

    @staticmethod
    def error_timeout() -> str:
        return _t(
            ru="⚠️ Claude не ответил.\nПопробуйте ещё раз.",
            uz="⚠️ Claude javob bermadi.\nQaytadan urinib ko'ring.",
        )

    @staticmethod
    def error_limit() -> str:
        return _t(
            ru="⚠️ Лимит запросов исчерпан.\nПопробуйте позже.",
            uz="⚠️ So'rovlar limiti tugadi.\nKeyinroq urinib ko'ring.",
        )

    @staticmethod
    def error_credit_limit() -> str:
        return _t(
            ru="⚠️ Дневной лимит исчерпан.\nСообщите разработчику.",
            uz="⚠️ Kunlik limit tugadi.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def error_auth() -> str:
        return _t(
            ru="⚠️ Сбой доступа.\nСообщите разработчику.",
            uz="⚠️ Kirishda xatolik.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def classify_error(error_text: str) -> ClassifiedError:
        # Order matters — substrings overlap (design §5). #5 auth → #4 credit/
        # usage limit → #1 overloaded → #2 timeout → #3 rate/limit → else #6.
        low = error_text.lower()
        if any(s in low for s in ("auth", "credential", "api key", "oauth")):
            return ClassifiedError.of(ClaudeBannerTemplates.error_auth(), "auth")
        if "credit" in low or "usage limit" in low:
            return ClassifiedError.of(
                ClaudeBannerTemplates.error_credit_limit(), "credit_limit"
            )
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError.of(
                ClaudeBannerTemplates.error_server(), "server_overloaded"
            )
        if "timeout" in low:
            return ClassifiedError.of(ClaudeBannerTemplates.error_timeout(), "timeout")
        if "rate" in low or "limit" in low:
            return ClassifiedError.of(ClaudeBannerTemplates.error_limit(), "rate_limit")
        return ClassifiedError.of(ClaudeBannerTemplates.error_server(), "unknown")

    @staticmethod
    def retry_message(attempt_info: str) -> str:
        return _t(
            ru=f"⏳ Повторная попытка ({attempt_info}), подождите...",
            uz=f"⏳ Qayta urinish ({attempt_info}), kuting...",
        )

    @staticmethod
    def compacting_message() -> str:
        return _t(
            ru="🔄 Контекст сжимается, подождите...",
            uz="🔄 Kontekst siqilmoqda, kuting...",
        )
