"""Onboarding window templates."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class OnboardingTemplates:
    """Texts for onboarding window."""

    @staticmethod
    def help_instruction() -> str:
        return _t(
            ru=(
                "Как работать с ботом:\n\n"
                "1. Нажмите «✅ Понятно» — вы получите список из 10 контактов\n"
                "2. Нажмите кнопку с номером (1–10) — откроется карточка контакта\n"
                "3. Нажмите «📞 Позвонить» — начнётся звонок\n"
                "4. Карточка покажет «Звонок идёт...» — ждите результата\n"
                "5. Результат появится автоматически (до 1 минуты):\n"
                "   • ✅ Дозвонилась — разговор состоялся\n"
                "   • 📵 Не ответил / Занят — можно перезвонить\n"
                "6. Если не ответил — нажмите «🔄 Перезвонить» (одна попытка)\n"
                "7. Если карточка зависла дольше минуты —\n"
                "   нажмите «❗❗❗ Сбросить ожидание»\n"
                "   Появится кнопка «Позвонить» — можно попробовать снова\n"
                "8. Вернитесь к списку — нажмите «◀️ К списку»\n"
                "9. Когда все 10 контактов обработаны —\n"
                "   появится кнопка «🔄 Новый список»\n"
                "   Нажмите — получите следующие 10 контактов\n\n"
                "Не спешите нажимать «Сбросить ожидание» —\n"
                "подождите минуту, результат обычно приходит сам."
            ),
            uz=(
                "Bot bilan ishlash:\n\n"
                "1. «✅ Tushunarli» tugmasini bosing — 10 ta kontakt ro'yxati chiqadi\n"
                "2. Raqam tugmasini bosing (1–10) — kontakt kartasi ochiladi\n"
                "3. «📞 Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi\n"
                "4. Kartada «Qo'ng'iroq davom etmoqda...»"
                " ko'rsatiladi — natijani kuting\n"
                "5. Natija avtomatik chiqadi (1 daqiqagacha):\n"
                "   • ✅ Javob berdi — suhbat bo'ldi\n"
                "   • 📵 Javob bermadi / Band — qayta qo'ng'iroq qilish mumkin\n"
                "6. Javob bermasa — «🔄 Qayta qo'ng'iroq» bosing (bir urinish)\n"
                "7. Karta 1 daqiqadan ko'p qotib qolsa —\n"
                "   «❗❗❗ Kutishni bekor qilish» bosing\n"
                "   «Qo'ng'iroq qilish» tugmasi chiqadi — qayta urinish mumkin\n"
                "8. Ro'yxatga qaytish — «◀️ Ro'yxatga» bosing\n"
                "9. Barcha 10 kontakt tugagach —\n"
                "   «🔄 Yangi ro'yxat» tugmasi chiqadi\n"
                "   Bosing — keyingi 10 kontakt keladi\n\n"
                "«Kutishni bekor qilish» ni shoshilmang —\n"
                "1 daqiqa kuting, natija odatda o'zi keladi."
            ),
        )

    @staticmethod
    def btn_understood() -> str:
        return _t(
            ru="\u2705 Понятно",
            uz="\u2705 Tushunarli",
        )
