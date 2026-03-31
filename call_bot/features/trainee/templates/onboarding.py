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
                "━━ 📋 Список контактов ━━\n\n"
                "Вам будет выдано 10 контактов для обзвона\n\n"
                "Нажмите на номер — откроется карточка\n"
                "Цвет кнопки показывает статус:\n"
                "   🔵 — ещё не звонили\n"
                "   🟢 — дозвонились\n"
                "   🔴 — не дозвонились\n\n"
                "Когда все обработаны — "
                "нажмите «🔄 Новый список»"
            ),
            uz=(
                "━━ 📋 Kontaktlar ro'yxati ━━\n\n"
                "Sizga qo'ng'iroq qilish uchun "
                "10 ta kontakt beriladi\n\n"
                "Raqamni bosing — kontakt kartasi ochiladi\n"
                "Tugma rangi holatni ko'rsatadi:\n"
                "   🔵 — hali qo'ng'iroq qilinmagan\n"
                "   🟢 — javob berdi\n"
                "   🔴 — javob bermadi\n\n"
                "Hammasi tugagach — "
                "«🔄 Yangi ro'yxat» bosing"
            ),
        )

    @staticmethod
    def step_calling() -> str:
        """Message 2: How to make a call."""
        return _t(
            ru=(
                "━━ 📞 Как звонить ━━\n\n"
                "Откройте карточку контакта и нажмите "
                "«📞 Позвонить»\n\n"
                "У вас в наушниках пойдут гудки — это "
                "значит\nзвонок идёт. На экране появится "
                "надпись\n«📞 Звонок идёт... Ожидайте "
                "ответа»\n\n"
                "Когда звонок завершится, на карточке "
                "появится\nрезультат:\n"
                "   ✅ — вы поговорили с человеком\n"
                "   📵 — трубку не взяли\n"
                "   ☎️ — линия была занята\n"
                "   📴 — телефон выключен\n\n"
                "Если прошло 30 секунд, а результат "
                "не появился —\nнажмите 🔄 Обновить\n\n"
                "Чтобы вернуться к списку контактов —\n"
                "нажмите «◀️ К списку»"
            ),
            uz=(
                "━━ 📞 Qanday qo'ng'iroq qilish ━━\n\n"
                "Kontakt kartasini oching va "
                "«📞 Qo'ng'iroq qilish» bosing\n\n"
                "Quloqlikda signal eshitiladi — bu\n"
                "qo'ng'iroq ketayotganini bildiradi.\n"
                "Ekranda «📞 Qo'ng'iroq ketmoqda...» "
                "yozuvi chiqadi\n\n"
                "Qo'ng'iroq tugagach, kartada natija "
                "chiqadi:\n"
                "   ✅ — suhbat bo'ldi\n"
                "   📵 — javob bermadi\n"
                "   ☎️ — band\n"
                "   📴 — telefon o'chirilgan\n\n"
                "30 soniya o'tsa-yu natija chiqmasa —\n"
                "🔄 Yangilash bosing\n\n"
                "Ro'yxatga qaytish uchun —\n"
                "«◀️ Ro'yxatga» bosing"
            ),
        )

    @staticmethod
    def step_disposition() -> str:
        """Message 3: Disposition — what did you hear."""
        return _t(
            ru=(
                "━━ 🎧 После звонка ━━\n\n"
                "Выберите что произошло:\n\n"
                "Если поговорили:\n"
                "🟢 Хочет в программу · "
                "💬 Интересно, думает · "
                "👎 Не интересно\n"
                "👨 Мужчина · 🔁 Не поговорили · "
                "🔇 Не слышно\n\n"
                "Если не дозвонились — "
                "что слышали в наушниках:\n"
                "🔔 Гудки · ☎️ Занято · 📴 Выключен\n"
                "⏳ Недоступен · 🔒 Заблокирован · "
                "🚫 Не существует\n\n"
                "⚠️ Мы тестируем систему! Внимательно "
                "слушайте\nчто говорит автоответчик и "
                "выбирайте точный статус.\n\n"
                "Если подходящего статуса нет в списке "
                "—\nзапишите себе что слышали, потом "
                "покажете\nразработчику."
            ),
            uz=(
                "━━ 🎧 Qo'ng'iroqdan keyin ━━\n\n"
                "Nima bo'lganini tanlang:\n\n"
                "Gaplashgan bo'lsangiz:\n"
                "🟢 Dasturga xohlaydi · "
                "💬 Qiziqarli, o'ylayapti · "
                "👎 Qiziq emas\n"
                "👨 Erkak · 🔁 Gaplashmadik · "
                "🔇 Eshitilmaydi\n\n"
                "Javob bermagan bo'lsa — "
                "quloqlikda nima eshitdingiz:\n"
                "🔔 Signal · ☎️ Band · "
                "📴 O'chirilgan\n"
                "⏳ Mavjud emas · 🔒 Bloklangan · "
                "🚫 Raqam mavjud emas\n\n"
                "⚠️ Biz tizimni sinab ko'rmoqdamiz! "
                "Avtojavobgar\nnima deyotganini diqqat "
                "bilan eshiting va to'g'ri\n"
                "status tanlang.\n\n"
                "Ro'yxatda mos status bo'lmasa —\n"
                "nima eshitganingizni yozib qo'ying, "
                "keyin\ndasturchiga ko'rsatasiz."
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
