"""Bilingual toasts for the observer proposal surfaces — the wrong-presser
«who may press» toast and the outdated-supersede toast (f8a §4.1/§4.4; the f7
sent-stamp line is retired, confirmations now leave the group). RU/UZ pairs are
the canonical source; the lab surface is UZ."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ObserverTemplates:
    """Observer proposal display strings (RU/UZ pairs)."""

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
    def relay_preview_to_manager(name: str) -> str:
        """The relay-proposal preview header naming the manager (f8b §3.1 R2,
        owner-fixed RU verbatim — replaces the nameless «📨 Менеджеру:»). The
        doctor group is force-RU; the UZ half mirrors it with the name."""
        return _t(ru=f"📨 Менеджеру {name}:", uz=f"📨 Menejer {name}ga:")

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
    def relay_no_recipient() -> str:
        """f8c row 29: the ✅ toast on a lab General relay whose recipient cannot be
        resolved (no asking-manager in the thread, no doctor origin). The screen +
        row survive — the operator names the addressee in words and the new confirm
        supersedes. Wording owner-CONFIRMED 2026-07-20 (chat, f8c follow-up)."""
        return _t(
            ru="⚠️ Не понял, кому отправить — напишите, кому передать",
            uz="⚠️ Kimga yuborishni tushunmadim — kimga yetkazishni yozing",
        )
