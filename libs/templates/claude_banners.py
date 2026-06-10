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


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassifiedError:
    """Result of classifying a Claude-process error. Every category routes to
    logger.error → Telegram error topic (claude-sdk-memory design §2.5: errors
    are rare, reaction speed wins); `category` stays as a log field."""

    text: str
    category: ErrorCategory

    def banner_or(self, fallback: str) -> str:
        """The user banner: the category's shared text, or `fallback` when the
        error is unclassified (the surface's own «could not …» wording)."""
        return fallback if self.category == "unknown" else self.text


def log_claude_error(classified: ClassifiedError, event: str, **fields: object) -> None:
    """ONE choke point for Claude-error logging (design §2.5): always
    logger.error → TelegramErrorHandler → error topic. Kept as a helper so the
    routing rule cannot drift across the three Claude surfaces."""
    logger.error(event, category=classified.category, **fields)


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
        # Order matters — substrings overlap (claude-cli-rework design §5;
        # #3's rate-limit-shaped substrings: stale-flow-buttons-polish design
        # §2.2). #5 auth → #4 credit/usage limit → #1 overloaded → #2 timeout
        # → #3 rate-limit-shaped → else #6.
        low = error_text.lower()
        if any(s in low for s in ("auth", "credential", "api key", "oauth")):
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_auth(), category="auth"
            )
        if "credit" in low or "usage limit" in low:
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_credit_limit(), category="credit_limit"
            )
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_server(), category="server_overloaded"
            )
        if "timeout" in low:
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_timeout(), category="timeout"
            )
        if any(s in low for s in ("rate limit", "rate_limit", "ratelimit", "429")):
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_limit(), category="rate_limit"
            )
        return ClassifiedError(
            text=ClaudeBannerTemplates.error_server(), category="unknown"
        )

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
