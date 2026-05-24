from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class QATemplates:
    @staticmethod
    def enter_prompt() -> str:
        return _t(
            ru=(
                "❓ <b>Помощник</b>\n\n"
                "<b>Потенциальные анкеты</b> — ведём девушек от первого контакта "
                "до вылета: месячные → КОКи → анализы → врач → ДИФ → перелёт.\n\n"
                "Если вы здесь впервые — спросите:\n"
                "«Как правильно работать с потенциальными анкетами?»\n\n"
                "Или спрашивайте:\n"
                "• Что значит кнопка или статус?\n"
                "• Как назначить лечение / анализы?\n"
                "• Что делать если просрочено?\n"
                "• Когда отправлять в обзвон или архив?\n\n"
                "Напишите вопрос 👇"
            ),
            uz=(
                "❓ <b>Yordamchi</b>\n\n"
                "<b>Potensial anketalar</b> — qizlarni birinchi kontaktdan "
                "uchishgacha olib boramiz: hayz → KOK → tahlillar"
                " → shifokor → DIF → parvoz.\n\n"
                "Agar siz bu yerda birinchi marta bo'lsangiz — so'rang:\n"
                "«Potensial anketalar bilan qanday ishlash kerak?»\n\n"
                "Yoki savol bering:\n"
                "• Tugma yoki holat nimani anglatadi?\n"
                "• Davolanish / tahlillarni qanday belgilash?\n"
                "• Muddati o'tgan bo'lsa nima qilish kerak?\n"
                "• Qachon obzvonga yoki arxivga jo'natish kerak?\n\n"
                "Savolingizni yozing 👇"
            ),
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

    @staticmethod
    def error_server() -> str:
        return _t(
            ru=(
                "⚠️ Сервер временно недоступен.\n"
                "Попробуйте задать вопрос через пару минут."
            ),
            uz=(
                "⚠️ Server vaqtincha ishlamayapti.\n"
                "Bir necha daqiqadan keyin savolingizni bering."
            ),
        )

    @staticmethod
    def error_timeout() -> str:
        return _t(
            ru="⚠️ Claude не ответил.\nПопробуйте задать вопрос ещё раз.",
            uz="⚠️ Claude javob bermadi.\nSavolingizni qaytadan bering.",
        )

    @staticmethod
    def error_limit() -> str:
        return _t(
            ru="⚠️ Лимит запросов исчерпан.\nПопробуйте через 15 минут.",
            uz="⚠️ So'rovlar limiti tugadi.\n15 daqiqadan keyin urinib ko'ring.",
        )

    @staticmethod
    def error_unavailable() -> str:
        return _t(
            ru="⚠️ Помощник временно недоступен.\nОбратитесь к координатору.",
            uz="⚠️ Yordamchi vaqtincha ishlamayapti.\nKoordinatorga murojaat qiling.",
        )

    @staticmethod
    def truncated_suffix() -> str:
        return _t(
            ru="\n\n⚠️ Ответ обрезан. Задайте более конкретный вопрос.",
            uz="\n\n⚠️ Javob qisqartirildi. Aniqroq savol bering.",
        )
