"""Surface = DATA (design §3 / reuse §1.3). A surface is one registry row that
drives the engine (cwd/tools/pool/memory), the in-repo `ai/` brain dir,
and (via Surface) the MCP gate. Adding a partner group later = one row + one
brain file, not a new ClaudeProcessManager subclass.

MED0 registers ONLY `DOCUMENT_READER` live; later phases add their own rows. The
existing `NormalizerProcessManager` / `TreatmentNormalizerProcessManager`
subclasses are NOT migrated here (decision §0.4) — they keep running unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    DENY_WRITE_EXEC,
    ClaudeModel,
)
from libs.models.enums import Surface


@dataclass(frozen=True, slots=True)
class SurfaceConfig:
    surface: Surface
    brain_dir: str  # the in-repo ai/ brain dir (CLAUDE.md + .claude/rules/*.md)
    # "uz" lab · "ru" doctor · None = per UI lang. Closed set (brain language is
    # fixed per surface) so a typo can't silently mis-drive the brain.
    output_language: Literal["ru", "uz"] | None
    tools: str  # SDK built-in preset: "" none · "default" all · "WebSearch"
    pool: ClaudePool  # default vs lab
    memory: bool  # session_store on? (read_file = memory-less one-shot)
    model: ClaudeModel = "sonnet"  # lab surfaces → opus; sonnet = text-only default
    # Named shared fragments appended after the brain's own rules (DRY common/).
    common: tuple[str, ...] = ()
    # qa per-project plugin roots; empty for the single-brain surfaces.
    skills_roots: tuple[str, ...] = ()
    # Programmatic per-surface deny list (the per-bundle settings.json deny lists
    # were removed in the ai/ migration; see DENY_* in claude_process_manager).
    disallowed_tools: tuple[str, ...] = ()


SURFACES: dict[Surface, SurfaceConfig] = {}


def register_surface(cfg: SurfaceConfig) -> None:
    if cfg.surface in SURFACES:
        raise ValueError(f"surface {cfg.surface!r} already registered")
    SURFACES[cfg.surface] = cfg


def surface_config(surface: Surface) -> SurfaceConfig:
    return SURFACES[surface]


def build_document_reader_config(
    *, brain_dir: str, lab_pool: ClaudePool
) -> SurfaceConfig:
    """The one shared vision adapter's surface (design §3/§4): the read_file
    spawn TARGET. Memory-less one-shot per file, on the lab pool, SDK built-in
    vision enabled so the document-reader brain can read the image/PDF directly.
    Read is ALLOWED (the vision tool); only the write/exec tools are denied."""
    return SurfaceConfig(
        surface=Surface.DOCUMENT_READER,
        brain_dir=brain_dir,
        output_language=None,
        tools="default",
        pool=lab_pool,
        memory=False,
        model="opus",  # design §1.1: vision reads phone photos / multi-page PDFs
        disallowed_tools=DENY_WRITE_EXEC,  # Read ALLOWED — the vision tool
    )


def build_lab_operator_config(
    *, brain_dir: str, operator_pool: ClaudePool, messaging_path: str = ""
) -> SurfaceConfig:
    """The lab-operator surface (design §1.2). Opus text-reasoning over the
    reader's facts; UZ output; no SDK built-ins (its hands are the MCP read_file +
    record_analysis); memory-less — STATE/HISTORY rebuilt from the DB each call.
    `messaging_path` (the shared `ai/common/rules/messaging.md` fragment) is
    appended to the brain when supplied."""
    return SurfaceConfig(
        surface=Surface.LAB_OPERATOR,
        brain_dir=brain_dir,
        output_language="uz",
        tools="",
        pool=operator_pool,
        memory=False,
        model="opus",
        common=(messaging_path,) if messaging_path else (),
        disallowed_tools=DENY_ALL_FS,
    )
