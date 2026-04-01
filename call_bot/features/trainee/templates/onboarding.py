"""Onboarding templates — 3 step-by-step instruction messages."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class OnboardingTemplates:
    """Texts for onboarding step-by-step messages."""

    @staticmethod
    def step_contacts() -> str:
        """Message 1: Contact list overview."""
        return _t(
            ru=(
                "<b>━━ 📋 Список контактов ━━</b>\n\n"
                "Вам будет выдано 10 контактов для обзвона\n\n"
                "Нажмите на номер — откроется карточка\n"
                "Цвет кнопки показывает статус:\n"
                "   🔵 — ещё не звонили\n"
                "   🟢 — дозвонились\n"
                "   🔴 — не дозвонились\n\n"
                "Когда все обработаны —\n"
                "нажмите «🔄 Новый список»"
            ),
            uz=(
                "<b>━━ 📋 Kontaktlar ro'yxati ━━</b>\n\n"
                "Sizga qo'ng'iroq qilish uchun "
                "10 ta kontakt beriladi\n\n"
                "Raqamni bosing — kontakt kartasi ochiladi\n"
                "Tugma rangi holatni ko'rsatadi:\n"
                "   🔵 — hali qo'ng'iroq qilinmagan\n"
                "   🟢 — javob berdi\n"
                "   🔴 — javob bermadi\n\n"
                "Hammasi tugagach —\n"
                "«🔄 Yangi ro'yxat» bosing"
            ),
        )

    @staticmethod
    def step_calling() -> str:
        """Message 2: How to make a call."""
        return _t(
            ru=(
                "<b>━━ 📞 Как звонить ━━</b>\n\n"
                "Откройте карточку и нажмите «📞 Позвонить»\n\n"
                "В наушниках пойдут гудки — звонок идёт.\n"
                "На экране появится\n"
                "«📞 Звонок идёт... Ожидайте ответа»\n\n"
                "Когда звонок завершится, на карточке\n"
                "появится результат:\n"
                "   ✅ — Дозвонилась\n"
                "   📵 — Не берёт трубку или недоступен\n"
                "   ☎️ — Занято\n"
                "   ❌ — Неверный номер\n"
                "   🛑 — Пополните баланс\n"
                "   ⚠️ — Все линии заняты\n\n"
                "Если результат не появился —\n"
                "нажмите «🔄 Обновить»\n\n"
                "Вернуться к списку — «◀️ К списку»"
            ),
            uz=(
                "<b>━━ 📞 Qanday qo'ng'iroq qilish ━━</b>\n\n"
                "Kontakt kartasini oching va\n"
                "«📞 Qo'ng'iroq qilish» bosing\n\n"
                "Quloqlikda signal eshitiladi — "
                "qo'ng'iroq ketayotganini bildiradi.\n"
                "Ekranda «📞 Qo'ng'iroq ketmoqda...» "
                "yozuvi chiqadi\n\n"
                "Qo'ng'iroq tugagach, kartada natija chiqadi:\n"
                "   ✅ — Javob berdi\n"
                "   📵 — Telefon ko'tarmayapti yoki mavjud emas\n"
                "   ☎️ — Band\n"
                "   ❌ — Noto'g'ri raqam\n"
                "   🛑 — Balansni to'ldiring\n"
                "   ⚠️ — Barcha liniyalar band\n\n"
                "Natija chiqmasa —\n"
                "«🔄 Yangilash» bosing\n\n"
                "Ro'yxatga qaytish — «◀️ Ro'yxatga»"
            ),
        )

    @staticmethod
    def step_disposition() -> str:
        """Message 3: Disposition — what did you hear."""
        return _t(
            ru=(
                "<b>━━ 🎧 После звонка ━━</b>\n\n"
                "Если увидели ✅ — выберите:\n"
                "   🟢 Хочет в программу\n"
                "   💬 Интересно, думает\n"
                "   👎 Не интересно\n"
                "   👨 Мужчина\n"
                "   🔁 Не поговорили\n"
                "   🔇 Не слышно\n\n"
                "Если увидели 📵 ☎️ ❌ — что слышали:\n"
                "   🔔 Гудки шли\n"
                "   ☎️ Короткие гудки (занято)\n"
                "   📴 «Абонент выключен»\n"
                "   ⏳ «Абонент недоступен»\n"
                "   🔒 «Номер заблокирован»\n"
                "   🚫 «Номер не существует»\n\n"
                "⚠️ Внимательно слушайте автоответчик\n"
                "и выбирайте точный статус!"
            ),
            uz=(
                "<b>━━ 🎧 Qo'ng'iroqdan keyin ━━</b>\n\n"
                "Agar ✅ ko'rsangiz — tanlang:\n"
                "   🟢 Dasturga xohlaydi\n"
                "   💬 Qiziqarli, o'ylayapti\n"
                "   👎 Qiziq emas\n"
                "   👨 Erkak\n"
                "   🔁 Gaplashmadik\n"
                "   🔇 Eshitilmaydi\n\n"
                "Agar 📵 ☎️ ❌ ko'rsangiz — nima eshitdingiz:\n"
                "   🔔 Signal ketdi\n"
                "   ☎️ Qisqa signal (band)\n"
                "   📴 «Abonent o'chirilgan»\n"
                "   ⏳ «Abonent mavjud emas»\n"
                "   🔒 «Raqam bloklangan»\n"
                "   🚫 «Raqam mavjud emas»\n\n"
                "⚠️ Avtojavobgarni diqqat bilan eshiting\n"
                "va to'g'ri status tanlang!"
            ),
        )

    @staticmethod
    def ready_prompt_returning() -> str:
        """Short prompt for returning trainee."""
        return _t(
            ru="Готовы продолжить?",
            uz="Davom etishga tayyormisiz?",
        )

    @staticmethod
    def btn_next() -> str:
        return _t(ru="Далее →", uz="Keyingi →")

    @staticmethod
    def btn_understood() -> str:
        return _t(
            ru="\u2705 Понятно",
            uz="\u2705 Tushunarli",
        )
