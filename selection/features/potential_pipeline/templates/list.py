"""Empty-list placeholder text for the '⭐ Потенциальные' topic."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class EmptyListTemplates:
    """Bilingual (ru/uz) — language picked per trainee via `_lang_var`."""

    @staticmethod
    def no_candidates_yet() -> str:
        return _t(
            ru=(
                "📋 Потенциальные\n\n"
                "Пока нет кандидаток.\n"
                "Закончи обзвон — они появятся здесь."
            ),
            uz=(
                "📋 Potensial\n\n"
                "Hozircha nomzodlar yo'q.\n"
                "Qo'ng'iroqlarni tugating — ular shu yerda paydo bo'ladi."
            ),
        )
