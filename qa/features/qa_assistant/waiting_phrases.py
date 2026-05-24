from __future__ import annotations

import random

from libs.i18n import _t

_PHRASES: list[tuple[str, str]] = [
    ("🔍 Ищу в документации", "🔍 Hujjatlardan qidiraman"),
    ("📖 Читаю спецификации", "📖 Spetsifikatsiyalarni o'qiyapman"),
    ("🧠 Анализирую вопрос", "🧠 Savolni tahlil qilyapman"),
    ("💡 Формулирую ответ", "💡 Javobni shakllantiraman"),
    ("📋 Проверяю детали", "📋 Tafsilotlarni tekshiraman"),
    ("🔎 Ищу нужный раздел", "🔎 Kerakli bo'limni qidiraman"),
    ("📝 Собираю информацию", "📝 Ma'lumot yig'yapman"),
    ("🗂 Просматриваю треки", "🗂 Treklarni ko'rib chiqyapman"),
    ("🎯 Уточняю ответ", "🎯 Javobni aniqlashtiraman"),
    ("⚡ Почти готово", "⚡ Deyarli tayyor"),
    ("🌟 Подбираю лучший ответ", "🌟 Eng yaxshi javobni tanlayman"),
    ("📌 Нашла нужное", "📌 Kerakligini topdim"),
    ("🔬 Изучаю вопрос глубже", "🔬 Savolni chuqurroq o'rganyapman"),
    ("🧩 Складываю пазл", "🧩 Boshqotirmani yig'yapman"),
    ("📊 Сверяю данные", "📊 Ma'lumotlarni solishtiraman"),
    ("🎓 Вспоминаю детали", "🎓 Tafsilotlarni eslayapman"),
    ("🔗 Связываю факты", "🔗 Faktlarni bog'layapman"),
    ("🏃 Бегу за ответом", "🏃 Javob uchun yuguraman"),
    ("🍳 Готовлю ответ", "🍳 Javobni tayyorlayapman"),
    ("🎨 Оформляю красиво", "🎨 Chiroyli qilib rasmiylashtiryapman"),
    ("🧭 Ориентируюсь в спеках", "🧭 Speklarda yo'nalish olayapman"),
    ("📚 Листаю документы", "📚 Hujjatlarni varaqlayapman"),
    ("🔧 Настраиваю ответ", "🔧 Javobni sozlayapman"),
    ("🎪 Жонглирую фактами", "🎪 Faktlar bilan jonglyor qilaman"),
    ("🚀 Ускоряюсь", "🚀 Tezlashyapman"),
    ("🌈 Добавляю красок", "🌈 Ranglar qo'shyapman"),
    ("🎵 Подбираю слова", "🎵 So'zlarni tanlayman"),
    ("🧲 Притягиваю знания", "🧲 Bilimlarni tortaman"),
    ("🏗 Строю ответ", "🏗 Javobni quryapman"),
    ("✨ Полирую формулировку", "✨ Iborani sayqallayapman"),
]


def get_random_phrase() -> str:
    ru, uz = random.choice(_PHRASES)
    return _t(ru=ru, uz=uz)
