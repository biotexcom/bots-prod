"""Bilingual history templates (Phase S7).

Per `docs/potential/history.md`. Each event_type maps to one bilingual line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import escape
from typing import Any, Final, Literal

import structlog

from libs.i18n import _t
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

logger = structlog.get_logger(__name__)

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"


def _e(value: object) -> str:
    """Escape user-supplied text for inclusion in HTML-parsed Telegram messages.

    The render path uses parse_mode=HTML; raw `<`, `>`, `&` in reasons /
    descriptions / notes / pseudonyms break editMessageText.
    """
    return escape(str(value))


def _date_iso(s: str | None) -> str:
    """'2026-01-25' -> '25.01.2026' (ISO -> DD.MM.YYYY). Returns '?' on None."""
    if not s:
        return "?"
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime(_DD_MM_YYYY)
    except (ValueError, TypeError):
        return s


@dataclass(frozen=True, slots=True)
class HistoryTemplates:
    @staticmethod
    def title() -> str:
        return _t(ru="📜 История", uz="📜 Tarix")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def session_separator(
        *,
        name: str,
        start: str,
        end: str,
        you: bool,
    ) -> str:
        suffix_text = _t(ru=" ← ты", uz=" ← sen") if you else ""
        safe_name = _e(name)
        return _t(
            ru=f"━━━ Работа trainee {safe_name} ({start} – {end}){suffix_text} ━━━",
            uz=f"━━━ Trainee {safe_name} ishi ({start} – {end}){suffix_text} ━━━",
        )

    @staticmethod
    def truncated_older_hint(*, hidden: int) -> str:
        return _t(
            ru=f"... ({hidden} более старых событий скрыто — спроси owner'а)",
            uz=f"... ({hidden} eski voqea yashirilgan — owner'dan so'ra)",
        )

    @staticmethod
    def empty_placeholder() -> str:
        return _t(
            ru="📜 История пуста — нет событий для показа.",
            uz="📜 Tarix bo'sh — ko'rsatish uchun voqealar yo'q.",
        )

    @staticmethod
    def format(*, event: CandidateEvent, lang: Literal["ru", "uz"]) -> str:
        date_str = event.created_at.strftime(_DD_MM_YYYY)
        body = _format_body(event, lang=lang)
        return f"{date_str} — {body}"


def _format_body(
    event: CandidateEvent,
    *,
    lang: Literal["ru", "uz"],
) -> str:
    et = event.event_type
    p = event.payload
    is_uz = lang == "uz"

    if et == EventType.ADDED_TO_PIPELINE:
        disp = _e(p.get("disposition", "?"))
        return _t(
            ru=f"добавлена в Потенциальные (disposition: {disp})",
            uz=f"Potensialga qo'shildi (disposition: {disp})",
        )
    if et == EventType.ACTION_SCHEDULED:
        return _scheduled(p, is_uz=is_uz)
    if et == EventType.ACTION_EXTENDED:
        return _extended(p, is_uz=is_uz)
    if et == EventType.ACTION_COMPLETED:
        return _completed(p)
    if et == EventType.ACTION_CANCELLED:
        return _cancelled(p, is_uz=is_uz)
    if et == EventType.ANALYSIS_SUBMITTED:
        return _t(
            ru=f"✅ сдала анализы {_date_iso(p.get('submitted_at'))}",
            uz=f"✅ analizlarni topshirdi {_date_iso(p.get('submitted_at'))}",
        )
    if et == EventType.ANALYSIS_RESULT:
        return _verdict(p, is_uz=is_uz)
    if et == EventType.CONTACT_REJECTED:
        reason = _bilingual_field(p, "reason", is_uz=is_uz)
        return _t(
            ru=f'🔴 не подходит\n   "{reason}"',
            uz=f'🔴 mos kelmaydi\n   "{reason}"',
        )
    if et == EventType.CONTACT_ARCHIVED:
        reason = _bilingual_field(p, "reason", is_uz=is_uz)
        return _t(
            ru=f'🗑 отправлена в архив\n   "{reason}"',
            uz=f'🗑 arxivga yuborildi\n   "{reason}"',
        )
    if et == EventType.CONTACT_RETURNED_TO_QUEUE:
        reason = _bilingual_field(p, "reason", is_uz=is_uz)
        avail = _date_iso(p.get("available_from"))
        return _t(
            ru=f'↩️ вернули в обзвон (после {avail})\n   "{reason}"',
            uz=f"↩️ qayta qo'ng'iroqqa qaytarildi ({avail} dan keyin)\n   \"{reason}\"",
        )
    if et == EventType.CONTACT_JOINED_PROGRAM:
        return _t(ru="💉 попала в программу", uz="💉 dasturga kirdi")
    if et == EventType.CONTACT_NOT_JOINED_PROGRAM:
        reason = _bilingual_field(p, "reason", is_uz=is_uz)
        return _t(
            ru=f'🏁❌ не попала в программу\n   "{reason}"',
            uz=f'🏁❌ dasturga kirmadi\n   "{reason}"',
        )
    logger.warning(
        "history_unknown_event_type",
        event_id=event.id,
        contact_id=event.contact_id,
        event_type=et.value,
    )
    return _t(
        ru=f"⚠️ неизвестное событие: {et.value}",
        uz=f"⚠️ noma'lum voqea: {et.value}",
    )


def _bilingual_field(p: dict[str, Any], stem: str, *, is_uz: bool) -> str:
    """Pick `stem_uz` if uz else `stem_ru`. Falls back to legacy `stem`.

    Returns HTML-escaped text — every consumer concatenates the result into
    the parse_mode=HTML message body.
    """
    key = f"{stem}_uz" if is_uz else f"{stem}_ru"
    val = p.get(key)
    if val:
        return _e(val)
    return _e(p.get(stem) or "")


def _scheduled(p: dict[str, Any], *, is_uz: bool) -> str:
    kind = p.get("kind")
    if kind == "period_waiting":
        date = _date_iso(p.get("expected_date"))
        return _t(
            ru=f"⏳ ждём месячные до {date}",
            uz=f"⏳ oylik kutilmoqda {date} gacha",
        )
    if kind == "coke_course":
        date = _date_iso(p.get("start_date"))
        return _t(
            ru=f"💊 пьёт коки с {date}",
            uz=f"💊 koki {date} dan ichmoqda",
        )
    if kind == "analysis":
        date = _date_iso(p.get("appointment_date"))
        retake = ""
        if p.get("is_retake"):
            retake = _t(ru="пересдача ", uz="qayta topshirish ")
        return _t(
            ru=f"🧪 {retake}назначены на {date}",
            uz=f"🧪 {retake}{date} ga belgilangan",
        )
    if kind == "treatment":
        date = _date_iso(p.get("end_date"))
        descr = _bilingual_field(p, "description", is_uz=is_uz)
        return _t(
            ru=f'🤒 лечится до {date}\n   "{descr}"',
            uz=f'🤒 davolanmoqda {date} gacha\n   "{descr}"',
        )
    if kind == "other":
        date = _date_iso(p.get("end_date"))
        descr = _bilingual_field(p, "description", is_uz=is_uz)
        return _t(
            ru=f'💭 другое: "{descr}" до {date}',
            uz=f'💭 boshqa: "{descr}" {date} gacha',
        )
    logger.warning("history_unknown_scheduled_kind", kind=kind)
    return _t(
        ru=f"⚠️ неизвестный kind: {kind}",
        uz=f"⚠️ noma'lum kind: {kind}",
    )


def _extended(p: dict[str, Any], *, is_uz: bool) -> str:
    """Reschedules (new date) + treatment prolong (added description)."""
    if (date := p.get("new_appointment_date")) is not None:
        return _t(
            ru=f"📅 перенос анализов на {_date_iso(date)}",
            uz=f"📅 analizlarni {_date_iso(date)} ga ko'chirish",
        )
    if (date := p.get("new_expected_date")) is not None:
        return _t(
            ru=f"📅 перенос месячных к {_date_iso(date)}",
            uz=f"📅 oyliklarni {_date_iso(date)} ga ko'chirish",
        )
    if (date := p.get("new_end_date")) is not None:
        descr = _bilingual_field(p, "added_description", is_uz=is_uz)
        if descr:
            return _t(
                ru=f'📅 продление до {_date_iso(date)}\n   "{descr}"',
                uz=f'📅 {_date_iso(date)} gacha uzaytirish\n   "{descr}"',
            )
        return _t(
            ru=f"📅 продление до {_date_iso(date)}",
            uz=f"📅 {_date_iso(date)} gacha uzaytirish",
        )
    return _t(ru="📅 перенос (без даты)", uz="📅 ko'chirish (sanasiz)")


def _completed(p: dict[str, Any]) -> str:
    code = p.get("reason_code")
    if code == "period_started":
        return _t(ru="💊 месячные пришли", uz="💊 oyliklar keldi")
    if code == "coke_course_finished":
        return _t(ru="✅ закончила курс коки", uz="✅ koki kursini tugatdi")
    if code == "done":
        return _t(ru='✅ "Другое" — готово', uz='✅ "Boshqa" — tayyor')
    logger.warning("history_unknown_completed_reason_code", reason_code=code)
    return f"✅ {code}"


def _cancelled(p: dict[str, Any], *, is_uz: bool) -> str:
    code = p.get("reason_code")
    reason = _bilingual_field(p, "reason", is_uz=is_uz)
    label_map = {
        "no_show": _t(ru="❌ не пришла на анализы", uz="❌ analizga kelmadi"),
        "not_treated": _t(ru="❌ не лечилась", uz="❌ davolanmadi"),
        "stopped_coke": _t(
            ru="❌ перестала пить коки",
            uz="❌ kokini ichishni to'xtatdi",
        ),
        "period_cancelled": _t(
            ru="❌ отменено ожидание месячных",
            uz="❌ oylikni kutish bekor qilindi",
        ),
        "other_cancelled": _t(
            ru='❌ отменено "Другое"',
            uz='❌ "Boshqa" bekor qilindi',
        ),
    }
    str_code = str(code) if code else ""
    label = label_map.get(str_code)
    if label is None:
        logger.warning("history_unknown_cancelled_reason_code", reason_code=code)
        label = f"❌ {code}"
    if reason:
        return f'{label}\n   "{reason}"'
    return label


def _verdict(p: dict[str, Any], *, is_uz: bool) -> str:
    verdict = p.get("verdict")
    note = _bilingual_field(p, "doctor_note", is_uz=is_uz)
    if verdict == "ok":
        return _t(ru="✅ результат: всё ок", uz="✅ natija: hammasi yaxshi")
    if verdict == "treatment_needed":
        body = _t(ru="🤒 результат: лечение", uz="🤒 natija: davolanish")
        if note:
            return f'{body}\n   "{note}"'
        return body
    if verdict == "rejected":
        body = _t(ru="🔴 результат: не подходит", uz="🔴 natija: mos kelmaydi")
        if note:
            return f'{body}\n   "{note}"'
        return body
    logger.warning("history_unknown_verdict", verdict=verdict)
    return f"⚠️ {verdict}"
