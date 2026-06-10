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
    def could_not_answer() -> str:
        # Surface catch-all (design §2.8): the assistant has no Cancel button, so
        # the banner just invites a re-ask.
        return _t(
            ru="⚠️ Не получилось ответить. Задайте вопрос ещё раз.",
            uz="⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.",
        )
