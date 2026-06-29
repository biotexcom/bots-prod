from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class NormalizerBannerTemplates:
    @staticmethod
    def could_not_process() -> str:
        # Surface-specific catch-all (design §2.8): the normalizer screen always
        # carries a «Отмена» button, so the banner points at it.
        return _t(
            ru="⚠️ Не получилось обработать. Попробуйте ещё раз или нажмите «Отмена».",
            uz=(
                "⚠️ Qayta ishlab bo'lmadi. Qaytadan urinib ko'ring "
                "yoki «Bekor qilish» tugmasini bosing."
            ),
        )
