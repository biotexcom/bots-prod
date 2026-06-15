from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class QATemplates:
    @staticmethod
    def enter_prompt() -> str:
        # FINAL owner-locked copy (design §«❓ Home message copy»): ONE intro for
        # managers AND owner, 4 bold topic categories, generic examples, no
        # closing report line (the [📊] button is self-explanatory).
        return _t(
            ru=(
                "❓ <b>Помощник</b>\n\n"
                "Помогу разобраться в боте и соберу отчёт. Отвечу по темам:\n\n"
                "📞 <b>Звонки</b> — как идёт обзвон, статусы, кнопки\n"
                "💎 <b>Потенциальные</b> — ведение девушек по этапам\n"
                "📣 <b>Реклама</b> — заявки из Telegram и WhatsApp\n"
                "📋 <b>Анкета</b> — форма девушки\n\n"
                "Напишите вопрос своими словами — например, "
                "«как работает обзвон?» или «что значит этот значок?»."
            ),
            uz=(
                "❓ <b>Yordamchi</b>\n\n"
                "Botni tushunishga yordam beraman va hisobot yig'aman. "
                "Mavzular bo'yicha javob beraman:\n\n"
                "📞 <b>Qo'ng'iroqlar</b> — obzvon qanday ketmoqda, holatlar, "
                "tugmalar\n"
                "💎 <b>Potensial</b> — qizlarni bosqichma-bosqich yuritish\n"
                "📣 <b>Reklama</b> — Telegram va WhatsApp'dan arizalar\n"
                "📋 <b>Anketa</b> — qizning shakli\n\n"
                "Savolingizni o'z so'zlaringiz bilan yozing — masalan, "
                "«obzvon qanday ishlaydi?» yoki «bu belgi nimani anglatadi?»."
            ),
        )

    @staticmethod
    def report_button() -> str:
        return _t(
            ru="📊 Отчёт по Потенциальным",
            uz="📊 Potensial bo'yicha hisobot",
        )

    @staticmethod
    def building_report() -> str:
        return _t(ru="⏳ Собираю отчёт…", uz="⏳ Hisobot yig'ilmoqda…")

    @staticmethod
    def empty_report() -> str:
        return _t(
            ru="За этот период девушек нет",
            uz="Bu davr uchun qizlar yo'q",
        )

    @staticmethod
    def report_caption(window_phrase: str) -> str:
        return _t(
            ru=f"📊 Отчёт за {window_phrase} готов",
            uz=f"📊 {window_phrase} uchun hisobot tayyor",
        )

    @staticmethod
    def report_clarify() -> str:
        # Ambiguous free-text dates on the general surface (design §«context-aware
        # date interpretation»): one short clarification.
        return _t(
            ru="Собрать отчёт по Потенциальным за этот период?",
            uz="Shu davr uchun Potensial bo'yicha hisobot yig'aymi?",
        )

    @staticmethod
    def could_not_answer() -> str:
        # Surface catch-all (design §2.8): the assistant has no Cancel button, so
        # the banner just invites a re-ask.
        return _t(
            ru="⚠️ Не получилось ответить. Задайте вопрос ещё раз.",
            uz="⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.",
        )
