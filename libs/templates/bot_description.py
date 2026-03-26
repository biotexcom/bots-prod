"""Bot description — shared, set once at startup from main.py."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description — whole bot, not domain-specific."""

    @staticmethod
    def bot_name() -> str:
        return "Bitoexcom Bot"

    @staticmethod
    def description_ru() -> str:
        return (
            "🏥 Добро пожаловать в Biotexcom!\n\n"
            "Репродуктивная клиника Biotexcom рада приветствовать вас.\n"
            "Для начала работы нажмите кнопку «Старт» "
            "и следуйте инструкциям бота."
        )

    @staticmethod
    def short_description_ru() -> str:
        return "Biotexcom — внутренний бот компании"

    @staticmethod
    def description_uz() -> str:
        return (
            "🏥 Biotexcom ga xush kelibsiz!\n\n"
            "Biotexcom reproduktiv klinikasi sizni kutib oladi.\n"
            "Ishni boshlash uchun «Start» tugmasini bosing "
            "va bot ko'rsatmalariga amal qiling."
        )

    @staticmethod
    def short_description_uz() -> str:
        return "Biotexcom — kompaniyaning ichki boti"
