"""Bilingual texts for the topic-group surfaces — `TopicGroupGuard` and the
`TopicService` rebuild (design §3.12). RU/UZ pairs are the canonical source.

`use_buttons` («Пользуйтесь кнопками 👇») was deleted 2026-08-07 at zero
consumers: it was the guard's hint to a MEMBER who wrote where writing was not
allowed, and T27 opened General in the lab's rooms, so that branch has no
caller left. NOT to be confused with `ContentFilterTemplates.use_menu_buttons`
(«👆 Используйте кнопки меню»), a different string on a different surface that
is alive and serving `apps/ad_telegram`."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicGroupTemplates:
    @staticmethod
    def no_access() -> str:
        return _t(ru="🔴 У вас нет доступа", uz="🔴 Sizda ruxsat yo'q")

    @staticmethod
    def no_writing_here() -> str:
        """lab-one §4.7 (owner wording): General carries board cards only.

        Replaces `write_in_girl_topic` — the old hint told people where to go
        instead; the owner's line simply states the rule, and the message it
        answers now lives its 3 seconds beside it rather than vanishing under
        the reader's eyes."""
        return _t(ru="🔴 Здесь писать запрещено", uz="🔴 Bu yerda yozish taqiqlanadi")

    @staticmethod
    def only_operator_presses() -> str:
        """queue §12 (4)/(5): the arrival pair is the LABORANT's press alone.

        A room now holds doctors, nurses and managers beside the operator, and
        every one of them can see the card. Only the person physically at the
        laboratory knows whether the girl walked in, so everyone else gets this
        instead of marking somebody arrived by accident."""
        return _t(
            ru="🔴 Эту кнопку нажимает только лаборант",
            uz="🔴 Bu tugmani faqat laborant bosadi",
        )

    @staticmethod
    def file_unavailable() -> str:
        # Posted by the system rebuild (no per-user lang context) → both
        # languages at once, unlike the per-actor guard hints above.
        return "⚠️ файл недоступен / fayl mavjud emas"

    @staticmethod
    def topic_opened() -> str:
        # 📂 Mavzu toast after a (re)create — the button is already repainted 🟢.
        return _t(ru="Топик открыт", uz="Mavzu ochildi")

    @staticmethod
    def flood_wait(seconds: int) -> str:
        return _t(
            ru=f"Слишком часто — попробуйте через {seconds} секунд",
            uz=f"Juda tez-tez — {seconds} soniyadan keyin qayta urinib ko'ring",
        )
