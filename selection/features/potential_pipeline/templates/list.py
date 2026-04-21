"""Empty-list placeholder text for the '⭐ Потенциальные' topic."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EmptyListTemplates:
    """Russian-only for S1b; S7 adds bilingual variants."""

    @staticmethod
    def no_candidates_yet() -> str:
        return (
            "📋 Потенциальные\n\n"
            "Пока нет кандидаток.\n"
            "Закончи обзвон — они появятся здесь."
        )
