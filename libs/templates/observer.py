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
    def press_owner_toast(name: str) -> str:
        """Wrong-presser toast on ✅/✏️/◀ (f8a §4.1 R2) — shown ONLY to registry
        clinic members (everyone else gets the standard no-access toast). RU
        owner-fixed; the doctor group is force-RU so the UZ half is the formal
        mirror (proposed at Execute — lab reuse lands at f8c)."""
        return _t(ru=f"Подтвердить может: {name}", uz=f"Tasdiqlashi mumkin: {name}")

    @staticmethod
    def outdated_toast() -> str:
        """Any press on a SUPERSEDED message (f8a §4.4) — owner's exact wording
        incl. the icon. The doctor group is force-RU; the lab needs the UZ half
        (proposed at Execute, used from f8c)."""
        return _t(
            ru="⬇️ Устарело — новое предложение ниже",
            uz="⬇️ Eskirdi — yangi taklif quyida",
        )

    @staticmethod
    def relay_preview_to_manager() -> str:
        """The relay-proposal preview header (recipient line, design §4.3).
        Wording NOT owner-fixed — flagged in the phase hand-off for review."""
        return _t(ru="📨 Менеджеру:", uz="📨 Menejerga:")

    @staticmethod
    def relay_preview_to_lab() -> str:
        """The lab-bound relay preview header (RU mirror above the UZ text)."""
        return _t(ru="📨 В лабораторию:", uz="📨 Laboratoriyaga:")

    @staticmethod
    def relay_no_manager() -> str:
        """Appended to the proposal when the girl has no assigned manager at ✅
        (G7 — the buttons survive for a retry after assignment). Wording NOT
        owner-fixed — flagged in the phase hand-off."""
        return _t(
            ru="⚠️ Менеджер не назначен — отправить некому",
            uz="⚠️ Menejer tayinlanmagan — yuborib bo'lmadi",
        )

    @staticmethod
    def recipient_lab_name() -> str:
        """The sent-stamp's recipient word for a lab-bound relay."""
        return _t(ru="лаборатория", uz="laboratoriya")

    @staticmethod
    def recipient_manager_name() -> str:
        """The sent-stamp's recipient word on the lab confirm (§4.14)."""
        return _t(ru="менеджер", uz="menejer")
