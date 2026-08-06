"""Shared enums across all bots."""

from enum import StrEnum
from typing import Literal

# The media 3-way every file rides through the conduit (snapshot refs, album
# partitioning, relay payload `file_kinds`) — post-work reviewer finding: a
# plain `str` here let a typo silently misroute a file to the document arm.
type FileKind = Literal["photo", "video", "document"]


class ManagerRole(StrEnum):
    """Manager roles — stored as text in public.managers."""

    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"


class SpeakerRole(StrEnum):
    """Who wrote a relayed/prefixed line, as brains and the speech composer read
    it (owner 2026-07-15: English enum values, never string literals). Moved from
    apps.doctor at fix-2 (F2-45 — the libs-side composer keys its icon map on it);
    LAB_OPERATOR joined then (the 🔬 half of the icon set). Rights are a separate
    question (`verdict_rights`)."""

    DOCTOR = "doctor"
    CHIEF_DOCTOR = "chief_doctor"
    NURSE = "nurse"
    MANAGER = "manager"
    OWNER = "owner"
    LAB_OPERATOR = "lab_operator"


class Surface(StrEnum):
    """Which BRAIN is running. The MCP gate's second axis (design §5) and the
    `SurfaceConfig` registry key. Conduit tools are gated by surface, not by the
    human's role. Lives in libs.models so libs/llm/mcp can import it without crossing
    the aiogram/dishka/libs.models boundary (drift-locked)."""

    MANAGER_ANALYSES = "manager_analyses"
    TREATMENT = "treatment"
    LAB_OPERATOR = "lab_operator"
    DOCTOR_OPERATOR = "doctor_operator"  # 1st & 2nd — same brain, role in STATE
    DOCUMENT_READER = "document_reader"  # the read_file spawn TARGET — LIVE in MED0
    QA = "qa"


class LlmProvider(StrEnum):
    """Which LLM vendor served a call. Stored as text in call_bot.llm_usage."""

    GEMINI = "gemini"
    CLAUDE = "claude"


class LlmPurpose(StrEnum):
    """Why an LLM call was made. Stored as text in call_bot.llm_usage.purpose."""

    VISION = "vision"
    # 1d §D-4.11: the Gemini-Flash per-file label at capture — the analytics
    # discriminator for the classifier's llm_usage slice.
    CLASSIFY = "classify"
    # f7 §4.13: doctor-topic voice/video_note → text (the observer's ears).
    TRANSCRIBE = "transcribe"
    # T34 (C11): one human line carried from one room's language into the
    # other's — the two-rooms mirror's only LLM cost.
    TRANSLATE = "translate"


class FileSource(StrEnum):
    """Which surface an inbound file arrived through. Stored as text in
    call_bot.files.source (conduit total-capture, foundation §10)."""

    LAB = "lab"
    MANAGER = "manager"
    DOCTOR = "doctor"
    HARVEST = "harvest"


class FileCategory(StrEnum):
    """What a captured file IS. Stored as text in call_bot.files.category. In
    Conveyor-1a every row is written as UNCLASSIFIED; the remaining members are
    ready for the later Gemini-Flash per-file classifier (foundation §10)."""

    UNCLASSIFIED = "unclassified"
    PASSPORT = "passport"
    ANALYSIS_FORM = "analysis_form"
    CONCLUSION = "conclusion"
    ULTRASOUND_VIDEO = "ultrasound_video"
    RECEIPT = "receipt"
    # 1d C1: added for the classifier (a screenshot of a PDF/бланк is a real
    # delivery form); the shipped CONCLUSION member stays (add-member-first).
    SCREENSHOT = "screenshot"
    OTHER = "other"


class BloodType(StrEnum):
    """Blood type values stored in contacts."""

    I_POS = "I+"
    I_NEG = "I-"
    II_POS = "II+"
    II_NEG = "II-"
    III_POS = "III+"
    III_NEG = "III-"
    IV_POS = "IV+"
    IV_NEG = "IV-"
    UNKNOWN = "Не знаю"


class City(StrEnum):
    """Uzbekistan regions stored in contacts. DB stores Russian values."""

    TASHKENT = "Ташкент"
    ANDIJAN = "Андижанская"
    BUKHARA = "Бухарская"
    JIZZAKH = "Джизакская"
    KASHKADARYA = "Кашкадарьинская"
    NAVOI = "Навоийская"
    NAMANGAN = "Наманганская"
    SAMARKAND = "Самаркандская"
    SURKHANDARYA = "Сурхандарьинская"
    SYRDARYA = "Сырдарьинская"
    TASHKENT_REGION = "Ташкентская"
    FERGANA = "Ферганская"
    KHOREZM = "Хорезмская"
    KARAKALPAKSTAN = "Каракалпакстан"


class ContactStatus(StrEnum):
    """Contact distribution status."""

    NEW = "new"
    ASSIGNED = "assigned"
    CALLED = "called"
    WARM = "warm"
    HOT = "hot"
    ARCHIVED = "archived"
    BLOCKED = "blocked"
    IN_PROGRAM = "in_program"


class Disposition(StrEnum):
    """Disposition after a call — trainee's assessment of the contact."""

    WANTS_PROGRAM = "wants_program"
    THINKING = "thinking"
    REJECTED = "rejected"
    WRONG_GENDER = "wrong_gender"
    NOT_TALKED = "not_talked"
    NO_AUDIO = "no_audio"
    NO_ANSWER = "no_answer"
    # LEGACY (since 2026-07, obzvon-1): busy/phone_off/unavailable are no longer
    # written from the UI after the «Не дозвонилась» merge. DO NOT DELETE — old
    # DB rows/analytics carry them; assign_batch/STREAK still classify them.
    BUSY = "busy"
    PHONE_OFF = "phone_off"
    UNAVAILABLE = "unavailable"
    BLOCKED = "blocked"
    NOT_EXISTS = "not_exists"
    WRONG_NUMBER = "wrong_number"
    MANUALLY_ADDED = "manually_added"
