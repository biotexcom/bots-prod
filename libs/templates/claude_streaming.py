"""Shared Claude streaming templates — errors and status."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from libs.i18n import _t

type ErrorCategory = Literal[
    "server_overloaded",
    "timeout",
    "rate_limit",
    "credit_limit",
    "auth",
    "unknown",
]
type ErrorSeverity = Literal["transient", "serious"]


@dataclass(frozen=True, slots=True)
class ClassifiedError:
    """Result of classifying a Claude-process error.

    `severity` drives routing: transient → logger.warning (banner only, NO
    error topic); serious → logger.error (→ Telegram error topic).
    """

    text: str
    category: ErrorCategory
    severity: ErrorSeverity


@dataclass(frozen=True, slots=True)
class ClaudeStreamingTemplates:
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
            return ClassifiedError(
                ClaudeStreamingTemplates.error_auth(), "auth", "serious"
            )
        if "credit" in low or "usage limit" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_credit_limit(),
                "credit_limit",
                "serious",
            )
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_server(),
                "server_overloaded",
                "transient",
            )
        if "timeout" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_timeout(), "timeout", "serious"
            )
        if "rate" in low or "limit" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_limit(), "rate_limit", "transient"
            )
        return ClassifiedError(
            ClaudeStreamingTemplates.error_server(), "unknown", "serious"
        )

    @staticmethod
    def thinking_prefix() -> str:
        return "🤔 "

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
