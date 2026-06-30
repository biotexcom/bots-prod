"""Bilingual templates for the public ad-intake form."""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class AdIntakeTemplates:
    @staticmethod
    def greeting() -> str:
        return _t(
            ru=textwrap.dedent(
                """\
                Здравствуйте! 🌸 Спасибо, что заинтересовались нашей программой.
                Анкета займёт 1 минуту — менеджер сам вам перезвонит. 📞

                <b>Кого мы приглашаем:</b>
                👶 Суррогатное материнство — женщины 18–38 лет:
                   • есть хотя бы один свой здоровый ребёнок
                   • сама здорова
                   • не более одного кесарева сечения
                💚 Донор — женщины до 31 года включительно

                🔒 Все данные строго конфиденциальны. Никто, кроме менеджера, не увидит.

                <b>Чтобы начать заново — нажмите</b> 👉 /start
                Чтобы продолжить, нажмите кнопку ниже 👇"""
            ),
            uz=textwrap.dedent(
                """\
                Assalomu alaykum! 🌸 Dasturimizga qiziqqaningiz uchun rahmat.
                Anketa 1 daqiqa vaqt oladi — menejer o'zi sizga qo'ng'iroq qiladi. 📞

                <b>Biz kimni taklif qilamiz:</b>
                👶 Surrogat onalik — 18–38 yoshli ayollar:
                   • kamida bitta sog'lom farzandi bor
                   • o'zi sog'lom
                   • bittadan ortiq kesar kesimi bo'lmagan
                💚 Donor — 31 yoshgacha bo'lgan ayollar

                🔒 Barcha ma'lumotlar maxfiy. Menejerdan boshqa hech kim ko'rmaydi.

                <b>Qaytadan boshlash uchun</b> 👉 /start
                Davom etish uchun quyidagi tugmani bosing 👇"""
            ),
        )

    @staticmethod
    def ask_name() -> str:
        return _t(
            ru="<b>Как вас зовут? 😊 Напишите, пожалуйста, ваше имя.</b>",
            uz="<b>Ismingiz nima? 😊 Iltimos, ismingizni yozing.</b>",
        )

    @staticmethod
    def ask_age() -> str:
        return _t(
            ru="<b>Сколько вам полных лет?</b>",
            uz="<b>Necha yoshga to'ldingiz?</b>",
        )

    @staticmethod
    def ask_phone() -> str:
        return _t(
            ru=textwrap.dedent(
                """\
                <b>📞 Ваш номер телефона</b>
                Менеджер наберёт вас по мобильной связи (обычный звонок, не Telegram).
                Например: <code>998 90 123 45 67</code>"""
            ),
            uz=textwrap.dedent(
                """\
                <b>📞 Telefon raqamingiz</b>
                Menejer sizga oddiy qo'ng'iroq qiladi (Telegram emas, mobil aloqa).
                Masalan: <code>998 90 123 45 67</code>"""
            ),
        )

    @staticmethod
    def summary(*, name: str, age: int, phone: str) -> str:
        return _t(
            ru=(
                "Проверьте, всё ли верно 👇\n\n"
                f"👤 Имя: <b>{name}</b>\n"
                f"🎂 Возраст: <b>{age}</b>\n"
                f"📞 Телефон: <code>{phone}</code>"
            ),
            uz=(
                "Hammasi to'g'rimi, tekshiring 👇\n\n"
                f"👤 Ism: <b>{name}</b>\n"
                f"🎂 Yosh: <b>{age}</b>\n"
                f"📞 Telefon: <code>{phone}</code>"
            ),
        )

    @staticmethod
    def edit_menu(*, name: str, age: int, phone: str) -> str:
        return _t(
            ru=(
                "Что исправить?\n\n"
                f"👤 Имя: <b>{name}</b>\n🎂 Возраст: <b>{age}</b>\n"
                f"📞 Телефон: <code>{phone}</code>"
            ),
            uz=(
                "Nimani to'g'rilaymiz?\n\n"
                f"👤 Ism: <b>{name}</b>\n🎂 Yosh: <b>{age}</b>\n"
                f"📞 Telefon: <code>{phone}</code>"
            ),
        )

    @staticmethod
    def final_named(*, name: str, pseudonym: str) -> str:
        return _t(
            ru=(
                f"Спасибо, {name}! 🌸 Ваша заявка принята ✅\n"
                f"С вами свяжется наш менеджер <b>{pseudonym}</b> в рабочее время:\n"
                "🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️"
            ),
            uz=(
                f"Rahmat, {name}! 🌸 Arizangiz qabul qilindi ✅\n"
                f"Menejerimiz <b>{pseudonym}</b> ish vaqtida siz bilan bog'lanadi:\n"
                "🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️"
            ),
        )

    @staticmethod
    def final_generic(*, name: str) -> str:
        return _t(
            ru=(
                f"Спасибо, {name}! 🌸 Ваша заявка принята ✅\n"
                "С вами свяжется наш менеджер в рабочее время:\n"
                "🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️"
            ),
            uz=(
                f"Rahmat, {name}! 🌸 Arizangiz qabul qilindi ✅\n"
                "Menejerimiz ish vaqtida siz bilan bog'lanadi:\n"
                "🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️"
            ),
        )

    @staticmethod
    def already_in_work(*, pseudonym: str) -> str:
        return _t(
            ru=(
                f"Вы уже у нас 🙌 С вами работает менеджер <b>{pseudonym}</b>. "
                "Она скоро свяжется с вами."
            ),
            uz=(
                f"Siz allaqachon bizdasiz 🙌 Siz bilan menejer <b>{pseudonym}</b> "
                "ishlayapti. U tez orada bog'lanadi."
            ),
        )

    @staticmethod
    def already_submitted() -> str:
        return _t(
            ru="Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами.",
            uz="Siz allaqachon ariza qoldirgansiz 🙌 menejer tez orada bog'lanadi.",
        )

    @staticmethod
    def post_submit_hint() -> str:
        return _t(
            ru=(
                "Анкета уже отправлена ⏳ Дождитесь ответа менеджера.\n"
                "Повторно отправить можно через 24 часа — нажмите /start"
            ),
            uz=(
                "Ariza allaqachon yuborilgan ⏳ Menejer javobini kuting.\n"
                "Qayta yuborish 24 soatdan keyin — /start bosing"
            ),
        )

    @staticmethod
    def age_rejected() -> str:
        return _t(
            ru=(
                "Спасибо, что обратились! 🌸 К сожалению, по условиям программы "
                "мы не можем вас принять. Желаем вам всего доброго 💛"
            ),
            uz=(
                "Murojaatingiz uchun rahmat! 🌸 Afsuski, dastur shartlariga ko'ra "
                "sizni qabul qila olmaymiz. Sizga ezgu tilaklar 💛"
            ),
        )

    @staticmethod
    def err_name() -> str:
        return _t(
            ru="Имя — только буквами, от 2 до 60 символов 🙏",
            uz="Ism — faqat harflar bilan, 2 dan 60 belgigacha 🙏",
        )

    @staticmethod
    def err_age_not_number() -> str:
        return _t(
            ru="Возраст напишите цифрами, например 27.",
            uz="Yoshni raqam bilan yozing, masalan 27.",
        )

    @staticmethod
    def err_phone() -> str:
        return _t(
            ru="Нужен узбекский мобильный номер 🇺🇿\nНапример: 998 90 123 45 67",
            uz="O'zbek mobil raqami kerak 🇺🇿\nMasalan: 998 90 123 45 67",
        )

    @staticmethod
    def submit_failed() -> str:
        # Names the exact button still on screen (_summary_kb is kept on error);
        # the old text promised "менеджер уведомлён" which was untrue (errors go
        # to the owner's error topic) — design decision 9, owner-approved.
        return _t(
            ru="Заявка не отправилась 😔\nНажмите «✅ Отправить» ещё раз.",
            uz="Ariza yuborilmadi 😔\n«✅ Yuborish» tugmasini yana bir marta bosing.",
        )

    @staticmethod
    def btn_start() -> str:
        return _t(ru="📝 Оставить заявку", uz="📝 Ariza qoldirish")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="✖️ Отмена", uz="✖️ Bekor qilish")

    @staticmethod
    def btn_submit() -> str:
        return _t(ru="✅ Отправить", uz="✅ Yuborish")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'rilash")

    @staticmethod
    def btn_edit_name() -> str:
        return _t(ru="✏️ Имя", uz="✏️ Ism")

    @staticmethod
    def btn_edit_age() -> str:
        return _t(ru="✏️ Возраст", uz="✏️ Yosh")

    @staticmethod
    def btn_edit_phone() -> str:
        return _t(ru="✏️ Номер", uz="✏️ Raqam")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="⬅️ Назад", uz="⬅️ Orqaga")
