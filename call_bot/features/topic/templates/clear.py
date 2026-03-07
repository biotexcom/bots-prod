"""Clear templates."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ClearTemplates:
    """Clear flow messages."""

    @staticmethod
    def cleared() -> str:
        return _t(ru="✅ Очищено", uz="✅ Tozalandi")
