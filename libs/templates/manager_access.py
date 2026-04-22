"""Manager access middleware templates (shared across features)."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ManagerAccessTemplates:
    """Texts for `libs/middleware/feature/manager_access.py::ManagerAccessMiddleware`."""

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="У вас нет доступа",
            uz="Sizda ruxsat yo'q",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Sizning ruxsatingiz bekor qilingan",
        )
