"""Bilingual detail-row tokens for the .xlsx (docs/system/apps/qa/report.md
§«Report shape — column → event source»). The report renders in the REQUESTING
manager's language — every label
goes through `_t(ru=…, uz=…)` and reads the per-request `_lang_var` (set by
LangMiddleware, copied into the asyncio.to_thread build). Icons are identical to
the screens (ActionIcon / status_circle). The Uzbek for medical/action terms is
VERBATIM from the card/list code (`_t` pairs) — Hayz, Koklar, Tahlillar,
1-shifokor, Davolash, 2-shifokor, DIF, Parvoz, Boshqa, Donor — not invented.
Dataclass-template style per templates.md CRITICAL #2/#3."""

from __future__ import annotations

from dataclasses import dataclass

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.models.enums import ProgramType
from libs.core.i18n import _t

DASH: str = "—"


@dataclass(frozen=True, slots=True)
class DetailTemplates:
    @staticmethod
    def program_token(program_type: ProgramType | None) -> str:
        match program_type:
            case ProgramType.SURROGATE:
                return _t(ru="🤰 Сурмама", uz="🤰 Surma'ma")
            case ProgramType.SURROGATE_DONOR:
                return _t(ru="🤰🥚 Сурмама + донор", uz="🤰🥚 Surma'ma + donor")
            case ProgramType.DONOR:
                return _t(ru="🥚 Донор", uz="🥚 Donor")
            case None:
                return _t(ru="—", uz="—")

    @staticmethod
    def source_token(source: str | None, *, manually_added: bool = False) -> str:
        if source == "telegram_ad":
            return _t(ru="📣 Реклама Telegram", uz="📣 Reklama Telegram")
        if source == "whatsapp":
            return _t(ru="💬 Реклама WhatsApp", uz="💬 Reklama WhatsApp")
        if manually_added:
            return "—"
        return _t(ru="📞 Обзвон", uz="📞 Obzvon")

    @staticmethod
    def entry_token(disposition: str | None) -> str:
        match disposition:
            case "wants_program":
                return _t(ru="🟢 Хочет в программу", uz="🟢 Dasturga xohlaydi")
            case "thinking":
                return _t(ru="💬 Думает", uz="💬 O'ylayapti")
            case "manually_added":
                return _t(ru="➕ Добавлена вручную", uz="➕ Qo'lda qo'shilgan")
            case _:
                return _t(ru="🆕 нет действий", uz="🆕 harakat yo'q")

    @staticmethod
    def reentry_tag() -> str:
        return _t(ru="повторно", uz="qayta")

    # Action WORD per icon (the icon is prepended). Uzbek VERBATIM from the
    # card/list `_t` pairs (render/*_line.py + sub-card menus).
    @staticmethod
    def action_word(icon: ActionIcon) -> str:
        match icon:
            case ActionIcon.PERIOD:
                return _t(ru="Месячные", uz="Hayz")
            case ActionIcon.COKE:
                return _t(ru="КОК", uz="Koklar")
            case ActionIcon.ANALYSES:
                return _t(ru="Анализы", uz="Tahlillar")
            case ActionIcon.DOCTOR_1ST:
                return _t(ru="Врач 1", uz="1-shifokor")
            case ActionIcon.TREATMENT:
                return _t(ru="Лечение", uz="Davolash")
            case ActionIcon.DOCTOR_2ND:
                return _t(ru="Врач 2 (донор)", uz="2-shifokor (donor)")
            case ActionIcon.OTHER:
                return _t(ru="Другое", uz="Boshqa")
            case ActionIcon.DIF:
                return _t(ru="ДИФ-инъекция", uz="DIF in'ektsiya")
            case ActionIcon.FLIGHT:
                return _t(ru="Вылет", uz="Parvoz")

    @staticmethod
    def action_label(
        icon: ActionIcon, *, repeat: bool = False, supplement: bool = False
    ) -> str:
        # A redo/change qualifier goes on a NEW LINE, the word in **bold**
        # (rendered by the report's rich-text column), so the step reads
        # «Врач 1 / повтор».
        word = f"{icon.value} {DetailTemplates.action_word(icon)}"
        if repeat:
            return f"{word}\n**{_t(ru='повтор', uz='qayta')}**"
        if supplement:
            suffix = _t(ru="дополнение", uz="qo'shimcha")
            return f"{word}\n**{suffix}**"
        return word

    @staticmethod
    def subrow_reschedule() -> str:
        return _t(ru="↳ **перенос**", uz="↳ **ko'chirish**")

    @staticmethod
    def subrow_extension() -> str:
        return _t(ru="↳ **продление**", uz="↳ **uzaytirish**")

    @staticmethod
    def subrow_came() -> str:
        # 1d §D-4.4: the lab reported she came to give samples.
        return _t(ru="↳ **пришла**", uz="↳ **keldi**")

    @staticmethod
    def subrow_lab_message() -> str:
        return _t(
            ru="↳ **сообщение лаборатории**", uz="↳ **laboratoriya xabari**"
        )

    @staticmethod
    def exit_archive() -> str:
        return _t(ru="🗑 Архив", uz="🗑 Arxiv")

    @staticmethod
    def exit_to_calling() -> str:
        return _t(ru="↩️ В обзвон", uz="↩️ Obzvonga")

    @staticmethod
    def exit_reassigned() -> str:
        return _t(ru="🔄 Передана", uz="🔄 O'tkazilgan")
