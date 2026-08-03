"""Surface = DATA (design §3 / reuse §1.3). A surface is one registry row that
drives the engine (cwd/tools/pool/memory), the in-repo `ai/` brain dir,
and (via Surface) the MCP gate. Adding a partner group later = one row + one
brain file, not a new ClaudeProcessManager subclass.

Every Claude surface except the QA assistant is registered here and built from
its `SurfaceConfig`: `DOCUMENT_READER` (libs/providers/vision.py),
`LAB_OPERATOR` + the lab dialog (apps/lab/providers/), and `MANAGER_ANALYSES` +
`TREATMENT` (the two normalizer managers,
apps/potential/providers/normalizer.py). A manager's model / pool /
memory come from the builder below, NOT from the subclass — the class default is
only a fallback, so read the builder to know what a surface actually runs.

The QA assistant is the one exception: it builds its manager directly
(apps/qa/providers/qa_provider.py) — its skills-plugin wiring has no
SurfaceConfig row; the builder/StrEnum refactor that would absorb it is
parked until right before ф5 (design §4.23-H item 6).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    DENY_WRITE_EXEC,
    MODEL_OPUS,
    ClaudeModel,
    ResumeFallback,
)
from libs.llm.engine.redis_session_store import Surface as MemoryNamespace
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
    model: ClaudeModel = MODEL_OPUS  # owner 2026-07-27: Opus 5 everywhere (greppable)
    # Named shared fragments appended after the brain's own rules (DRY common/).
    common: tuple[str, ...] = ()
    # qa per-project plugin roots; empty for the single-brain surfaces.
    skills_roots: tuple[str, ...] = ()
    # Programmatic per-surface deny list (the per-bundle settings.json deny lists
    # were removed in the ai/ migration; see DENY_* in claude_process_manager).
    disallowed_tools: tuple[str, ...] = ()
    # The RedisSessionStore namespace when memory is on (config-declares the
    # surface's memory group). None for memory-less surfaces. Same closed set as
    # the store's own `Surface` literal, so a typo can't split a manager's memory.
    memory_namespace: MemoryNamespace | None = None
    # The CLI turn cap for this surface. None drops the cap entirely — the way
    # QA's DIRECTLY-built manager runs (no SurfaceConfig row; no config here
    # sets None today). A rich producer compose turn is read_file +
    # search_identity + record_identity_answer + link_by_passport +
    # set_switch_program + send_to_lab + the reply — about 8 assistant turns.
    max_turns: int | None = 3
    # What a TRUE resume failure does on this surface (vision-speed §4.10):
    # "retry_bare" re-asks on a fresh session, "fail_and_clear" drops the dead
    # session so the NEXT message rebuilds a full preamble.
    resume_fallback: ResumeFallback = "retry_bare"

    @property
    def memory(self) -> bool:
        """Session store on? Derived from `memory_namespace` (single source of
        truth — a surface with a namespace has memory, one without does not; the
        two can no longer disagree)."""
        return self.memory_namespace is not None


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
        model=MODEL_OPUS,  # owner 2026-07-27: Opus 5 everywhere (vision incl.)
        disallowed_tools=DENY_WRITE_EXEC,  # Read ALLOWED — the vision tool
    )


def build_lab_operator_config(
    *,
    brain_dir: str,
    operator_pool: ClaudePool,
    common_paths: tuple[str, ...] = (),
) -> SurfaceConfig:
    """The lab-operator surface (design §1.2). Opus 5 text reasoning (owner
    2026-07-27) over the reader's facts; UZ output; no SDK built-ins — since
    lab-one §4.13 its ONE hand is `read_file` (the slotting tools it used to
    hold are retired: code slots, the brain answers exceptions and relays);
    memory-less — STATE/HISTORY rebuilt from the DB each call. `common_paths`
    (the shared `ai/common/rules/*` fragments — messaging, conductor,
    dialog-output) are appended to the brain in order."""
    return SurfaceConfig(
        surface=Surface.LAB_OPERATOR,
        brain_dir=brain_dir,
        output_language="uz",
        tools="",
        pool=operator_pool,
        model=MODEL_OPUS,  # owner 2026-07-27: Opus 5 everywhere
        common=common_paths,
        disallowed_tools=DENY_ALL_FS,
    )


def build_doctor_operator_config(
    *,
    brain_dir: str,
    operator_pool: ClaudePool,
    common_paths: tuple[str, ...] = (),
) -> SurfaceConfig:
    """The doctor-operator surface (ф5 §4.3): RU output (the doctor group is
    Russian; Ukrainian input is understood and answered in RU), no SDK built-ins
    (its hand is the MCP record_response). STATE/HISTORY are rebuilt from the DB
    at the first turn; the live interrogation resumes through the Redis session
    store (namespace "doctor", keyed by the dialog's case id) — the engine is
    process-per-question, so resume happens ONLY via a store (ф5а §4.4).
    Sonnet 5, own pool."""
    return SurfaceConfig(
        surface=Surface.DOCTOR_OPERATOR,
        brain_dir=brain_dir,
        output_language="ru",
        tools="",
        pool=operator_pool,
        model=MODEL_OPUS,  # owner 2026-07-27: Opus 5 everywhere
        common=common_paths,
        disallowed_tools=DENY_ALL_FS,
        memory_namespace="doctor",  # ф5а D6: the doctor holds session memory now
    )


def build_normalizer_config(
    *,
    surface: Surface,
    brain_dir: str,
    claude_pool: ClaudePool,
    common: tuple[str, ...] = (),
) -> SurfaceConfig:
    """The manager's normalizer surface (foundation §4/§5). Sonnet 5 text
    reasoning (fix-2b §4.1); per-UI-language output; no SDK built-ins
    (tool-less in 1b); MEMORY on — one
    Redis session per manager-person, namespace "norm". Used for BOTH
    MANAGER_ANALYSES (regular) and TREATMENT — identical wiring today; the two are
    distinct surfaces so 1c can gate their tools apart."""
    return SurfaceConfig(
        surface=surface,
        brain_dir=brain_dir,
        output_language=None,  # per UI lang (normalizer flips ru/uz)
        tools="",  # no SDK built-ins
        pool=claude_pool,  # == DEFAULT_POOL (behaviour preserved)
        memory_namespace="norm",  # one memory per manager-person
        model=MODEL_OPUS,  # owner 2026-07-27: Opus 5 everywhere (supersedes
        # fix-2b §4.1 Sonnet default); the Конвейер-5 bake-off is the final
        # pre-prod check of this choice
        common=common,  # shared fragments (1c: conductor + dialog-output)
        disallowed_tools=DENY_ALL_FS,
        # vision-speed §4.10: only the ANALYSES dialog raises its ceiling and
        # refuses the bare-retry — TREATMENT is a short one-shot flow and keeps
        # the defaults.
        max_turns=10 if surface is Surface.MANAGER_ANALYSES else 3,
        resume_fallback=(
            "fail_and_clear" if surface is Surface.MANAGER_ANALYSES else "retry_bare"
        ),
    )
