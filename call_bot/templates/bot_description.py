"""Bot description and command texts — lifecycle, not feature-specific."""

from dataclasses import dataclass

from call_bot.i18n import _t


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description, set_my_commands. Bilingual via _t()."""

    @staticmethod
    def bot_description() -> str:
        return _t(
            ru="Бот для обзвона контактов",
            uz="Kontaktlarga qo'ng'iroq qilish uchun bot",
        )

    @staticmethod
    def cmd_start() -> str:
        return _t(
            ru="Начать работу",
            uz="Ishni boshlash",
        )
