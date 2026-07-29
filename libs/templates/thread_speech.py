"""The conversation thread's own words (fix-2 §4.5) — bilingual, one home.

`templates.md` §1/§11: no user-facing string lives in a renderer, and every one
of them goes through `_t(ru, uz)`.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ThreadSpeech:
    """Strings the thread MESSAGE itself renders (the buttons live per-app)."""

    @staticmethod
    def you() -> str:
        """How the manager's own lines are signed — «— Ты: …»."""
        return _t(ru="Ты", uz="Sen")

    @staticmethod
    def role_lab() -> str:
        """The lab's role label in the thread header."""
        return _t(ru="лаборатория", uz="laboratoriya")

    @staticmethod
    def role_doctor() -> str:
        """A doctor's role label in the thread header."""
        return _t(ru="врач", uz="shifokor")

    @staticmethod
    def fallback_lab_name() -> str:
        """Header name when the registry has none — never invent one."""
        return _t(ru="Лаборатория", uz="Laboratoriya")

    @staticmethod
    def fallback_doctor_name() -> str:
        """Header name when the registry has none — never invent one."""
        return _t(ru="Врач", uz="Shifokor")

    @staticmethod
    def file_photo() -> str:
        """Word-link label for a photo."""
        return _t(ru="📎 фото", uz="📎 rasm")

    @staticmethod
    def file_video() -> str:
        """Word-link label for a video — it wears its own icon."""
        return _t(ru="🎥 видео", uz="🎥 video")

    @staticmethod
    def file_document() -> str:
        """Word-link label for a document (also the legacy kind-less default)."""
        return _t(ru="📎 документ", uz="📎 hujjat")
