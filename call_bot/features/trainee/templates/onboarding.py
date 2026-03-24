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
                "📞 Как работать с ботом\n\n"
                "━━ Список контактов ━━\n"
                "1. Нажмите «✅ Понятно» — появится список из 10 контактов\n"
                "2. Нажмите на номер (1–10) — откроется карточка\n"
                "3. Цвет кнопки показывает результат:\n"
                "   🔵 синяя — ещё не звонили\n"
                "   🟢 зелёная — дозвонились\n"
                "   🔴 красная — не дозвонились\n"
                "4. Когда все обработаны — нажмите «🔄 Новый список»\n\n"
                "━━ Карточка контакта ━━\n"
                "5. Нажмите «📞 Позвонить» — начнётся звонок\n"
                "6. Подождите — результат появится сам (до 1 минуты):\n"
                "   • ✅ Дозвонились — разговор состоялся\n"
                "   • 📵 Не ответили — можно перезвонить\n"
                "7. ⏱ Говорите по телефону не более 10 минут!\n"
                "8. Если не ответили — нажмите «🔄 Перезвонить» (одна попытка)\n"
                "9. Нажмите «◀️ К списку» чтобы вернуться\n\n"
                "━━ Если что-то пошло не так ━━\n"
                "• Карточка не обновилась — подождите минуту "
                "и нажмите /start\n"
                "• Бот даст следующие 10 контактов — "
                "прогресс не потеряется"
            ),
            uz=(
                "📞 Bot bilan qanday ishlash kerak\n\n"
                "━━ Kontaktlar ro'yxati ━━\n"
                "1. «✅ Tushunarli» tugmasini bosing — 10 ta kontakt chiqadi\n"
                "2. Raqamni bosing (1–10) — kontakt kartasi ochiladi\n"
                "3. Tugma rangi natijani ko'rsatadi:\n"
                "   🔵 ko'k — hali qo'ng'iroq qilinmagan\n"
                "   🟢 yashil — javob berdi\n"
                "   🔴 qizil — javob bermadi\n"
                "4. Hammasi tugagach — «🔄 Yangi ro'yxat» bosing\n\n"
                "━━ Kontakt kartasi ━━\n"
                "5. «📞 Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi\n"
                "6. Kuting — natija o'zi chiqadi (1 daqiqagacha):\n"
                "   • ✅ Javob berdi — suhbat bo'ldi\n"
                "   • 📵 Javob bermadi — qayta qo'ng'iroq qilish mumkin\n"
                "7. ⏱ Telefon suhbati 10 daqiqadan oshmasin!\n"
                "8. Javob bermasa — «🔄 Qayta qo'ng'iroq» bosing (bir marta)\n"
                "9. «◀️ Ro'yxatga» bosing — orqaga qaytasiz\n\n"
                "━━ Muammo bo'lsa ━━\n"
                "• Karta yangilanmasa — 1 daqiqa kuting "
                "va /start bosing\n"
                "• Bot keyingi 10 ta kontaktni beradi — "
                "progress yo'qolmaydi"
            ),
        )

    @staticmethod
    def ready_prompt() -> str:
        return _t(
            ru="Готовы начать?",
            uz="Boshlashga tayyormisiz?",
        )

    @staticmethod
    def btn_understood() -> str:
        return _t(
            ru="\u2705 Понятно",
            uz="\u2705 Tushunarli",
        )
