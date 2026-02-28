"""Bot description and command texts — lifecycle, not feature-specific."""

from dataclasses import dataclass

from call_bot.i18n import _t


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description, set_my_commands. Bilingual via _t()."""

    @staticmethod
    def bot_name() -> str:
        return "Call Bot"

    @staticmethod
    def bot_description() -> str:
        return _t(
            ru=(
                "Бот помогает организовать обзвон контактов: "
                "получайте списки, звоните прямо из чата "
                "и отмечайте результат каждого звонка"
            ),
            uz=(
                "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
                "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
                "va har bir qo'ng'iroq natijasini belgilang"
            ),
        )

    @staticmethod
    def short_description() -> str:
        return _t(
            ru="Бот для организации обзвона контактов и учёта результатов звонков",
            uz="Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot",
        )

    @staticmethod
    def cmd_start() -> str:
        return _t(
            ru="Начать работу",
            uz="Ishni boshlash",
        )

    @staticmethod
    def cmd_help() -> str:
        return _t(
            ru="Инструкция",
            uz="Ko'rsatma",
        )
