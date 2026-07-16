"""Bilingual texts for the f7 observer proposal surfaces — the sent-stamp line
appended at the bottom of a confirmed relay proposal (owner Q4, 2026-07-16).
RU/UZ pairs are the canonical source; the lab surface is UZ."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ObserverTemplates:
    """Observer proposal display strings (RU/UZ pairs)."""

    @staticmethod
    def proposal_sent_stamp(name: str) -> str:
        """Appended by edit after ✅ delivers a relay — the visible trace; the
        fate row stays the truth (G9)."""
        return _t(ru=f"✅ Отправлено — {name}", uz=f"✅ Yuborildi — {name}")

    @staticmethod
    def relay_preview_to_manager() -> str:
        """The relay-proposal preview header (recipient line, design §4.3).
        Wording NOT owner-fixed — flagged in the phase hand-off for review."""
        return _t(ru="📨 Менеджеру:", uz="📨 Menejerga:")

    @staticmethod
    def relay_preview_to_lab() -> str:
        """The lab-bound relay preview header (RU mirror above the UZ text)."""
        return _t(ru="📨 В лабораторию:", uz="📨 Laboratoriyaga:")
