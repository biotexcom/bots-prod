"""Bot description templates — call_bot specific."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CallBotDescriptionTemplates:
    """Texts for set_my_description — call_bot domain."""

    @staticmethod
    def bot_name() -> str:
        return "Call Bot"

    @staticmethod
    def description_ru() -> str:
        return (
            "Бот помогает организовать обзвон контактов: "
            "получайте списки, звоните прямо из чата "
            "и отмечайте результат каждого звонка"
        )

    @staticmethod
    def description_uz() -> str:
        return (
            "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
            "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
            "va har bir qo'ng'iroq natijasini belgilang"
        )

    @staticmethod
    def short_description_ru() -> str:
        return "Бот для организации обзвона контактов и учёта результатов звонков"

    @staticmethod
    def short_description_uz() -> str:
        return "Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot"
