"""Surface = DATA (design §3 / reuse §1.3). A surface is one registry row that
drives the engine (cwd/tools/pool/memory), the per-surface setup-script bundle,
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
from libs.llm.engine.claude_process_manager import ClaudeModel
from libs.models.enums import Surface


@dataclass(frozen=True, slots=True)
class SurfaceConfig:
    surface: Surface
    bundle_dir: str  # cwd = the brain bundle the setup-script built
    # "uz" lab · "ru" doctor · None = per UI lang. Closed set (brain language is
    # fixed per surface) so a typo can't silently mis-drive the brain.
    output_language: Literal["ru", "uz"] | None
    tools: str  # SDK built-in preset: "" none · "default" all · "WebSearch"
    pool: ClaudePool  # default vs lab
    memory: bool  # session_store on? (read_file = memory-less one-shot)
    model: ClaudeModel = "sonnet"  # lab surfaces → opus; sonnet = text-only default


SURFACES: dict[Surface, SurfaceConfig] = {}


def register_surface(cfg: SurfaceConfig) -> None:
    if cfg.surface in SURFACES:
        raise ValueError(f"surface {cfg.surface!r} already registered")
    SURFACES[cfg.surface] = cfg


def surface_config(surface: Surface) -> SurfaceConfig:
    return SURFACES[surface]


def build_document_reader_config(
    *, bundle_dir: str, lab_pool: ClaudePool
) -> SurfaceConfig:
    """The one shared vision adapter's surface (design §3/§4): the read_file
    spawn TARGET. Memory-less one-shot per file, on the lab pool, SDK built-in
    vision enabled so the document-reader brain can read the image/PDF directly."""
    return SurfaceConfig(
        surface=Surface.DOCUMENT_READER,
        bundle_dir=bundle_dir,
        output_language=None,
        tools="default",
        pool=lab_pool,
        memory=False,
        model="opus",  # design §1.1: vision reads phone photos / multi-page PDFs
    )


def build_lab_operator_config(
    *, bundle_dir: str, operator_pool: ClaudePool
) -> SurfaceConfig:
    """The lab-operator surface (design §1.2). Opus text-reasoning over the
    reader's facts; UZ output; no SDK built-ins (its hands are the MCP read_file +
    record_analysis); memory-less — STATE/HISTORY rebuilt from the DB each call."""
    return SurfaceConfig(
        surface=Surface.LAB_OPERATOR,
        bundle_dir=bundle_dir,
        output_language="uz",
        tools="",
        pool=operator_pool,
        memory=False,
        model="opus",
    )
