# Surface registry — surface = data (MED0 D2)

System reference for the `Surface` enum + `SurfaceConfig` registry that lets a new
Claude-driven partner group ship as *config + a brain file*, not a new
`ClaudeProcessManager` subclass.

## Files
- `libs/models/enums.py` — the `Surface` StrEnum (next to `ManagerRole`, so
  `libs/mcp` can import it without crossing the import boundary).
- `libs/llm/engine/normalizer_surface.py` — `SurfaceConfig`, the `SURFACES`
  registry, `register_surface`, `surface_config`, `build_document_reader_config`,
  `build_lab_operator_config`, `build_normalizer_config`.
- `scripts/setup_surface.sh` — generic per-surface brain-bundle builder.

## Surface enum
`MANAGER_ANALYSES`, `TREATMENT`, `LAB_OPERATOR`, `DOCTOR_OPERATOR`,
`DOCUMENT_READER`, `QA`. A surface names WHICH BRAIN is running. It is the MCP
gate's second axis (see `../mcp/surface-gate.md`) and the `SurfaceConfig`
registry key. Conduit tools are gated by surface, not by the human's role.

## SurfaceConfig
Frozen, slotted row: `surface`, `bundle_dir` (cwd = the brain bundle the
setup-script built), `output_language` (`"uz"` lab · `"ru"` doctor · `None` = per
UI language), `tools` (SDK built-in preset: `""` none · `"default"` all ·
`"WebSearch"`), `pool` (default vs lab), `memory` (session_store on?),
`memory_namespace` (the `RedisSessionStore` namespace when `memory=True` — the
store's own `Literal["qa","norm"]`; `None` for memory-less surfaces, so a typo
can't split a manager's memory).

## Registry
`SURFACES: dict[Surface, SurfaceConfig]`. `register_surface(cfg)` raises on a
duplicate; `surface_config(s)` raises `KeyError` for an unregistered surface.

## Registered surfaces
- `DOCUMENT_READER` — `build_document_reader_config(brain_dir, lab_pool)`:
  Sonnet 5 (`MODEL_SONNET`, fix-2b §4.1 — frontier vision for passports/MRZ),
  `output_language=None`, `tools="default"` (SDK built-in vision so the reader
  brain reads the image/PDF directly), `pool=lab_pool`, `memory=False` (one-shot
  per file). Registered inside `VisionProvider` (idempotent guard).
- `LAB_OPERATOR` — `build_lab_operator_config(brain_dir, operator_pool,
  common_paths)`: Sonnet 5 (`MODEL_SONNET`, fix-2b §4.1), `output_language="uz"`,
  `tools=""`, `memory=False`, `DENY_ALL_FS`. `common_paths` = (`messaging.md`,
  `conductor.md`, `dialog-output.md`, `uzbek-latin.md`) — the shared
  `ai/common/rules/*` fragments (1c §4.11; `uzbek-latin.md` added by Conveyor-2 ф1
  §4.23-B1 — the Latin-script rule's ONE home, wired into `apps/lab/providers/
  intake.py` AND `apps/lab/providers/dialog.py`).
- `MANAGER_ANALYSES` + `TREATMENT` (**Conveyor-1b**) — BOTH built by
  `build_normalizer_config(surface, brain_dir, claude_pool, common)`: one brain, two
  surfaces; Sonnet 5 (`MODEL_SONNET`, fix-2b §4.1 — QA alone stays Opus),
  `output_language=None` (per UI language),
  `tools=""`, `DENY_ALL_FS`, `memory=True` with `memory_namespace="norm"` (one
  memory per manager-person). Registered idempotently inside `NormalizerProvider`
  / `TreatmentNormalizerProvider` on first resolve. The two normalizer Dishka keys
  (`NormalizerProcessManager` / `TreatmentNormalizerProcessManager`) and the ≈20
  flow injections + `NormalizerKillMiddleware` are UNCHANGED — only *how the
  provider builds the manager* moved onto the registry. This replaces the earlier
  "not migrated" carve-out. **1c:** both providers attach
  `common=(conductor.md, dialog-output.md, uzbek-latin.md)` and FORWARD it into the
  manager ctor (pinned on the resolved prompt); `MANAGER_ANALYSES` additionally
  attaches `passport-authenticity.md` + `refusal-tone.md` (the treatment surface
  reads no passports). `uzbek-latin.md` is the Conveyor-2 ф1 §4.23-B1 home of the
  Latin-script rule — every surface that writes Uzbek includes it, so a manager
  working in Uzbek never gets a Cyrillic character.
  `read_file`'s registered surface set includes
  `MANAGER_ANALYSES` (passport reads — C1 pin in `test_read_file_tool.py`), and
  the four producer tools (`apps/potential/mcp_producer_tools.py`) are gated to
  `MANAGER_ANALYSES` only.

## setup_surface.sh
`setup_surface.sh <surface>` clones the brain bundle (copies the brain markdown to
`<dir>/CLAUDE.md`, writes a deny-Edit/Write/Bash `settings.json`). MED0 wires only
`document_reader` (cwd = the universal vision reader brain at
`ai/mcp/document-reader/CLAUDE.md`, authored at LAB2). MED0 does NOT change any
deploy config file — the script exists but is not wired into the deploy build
until the path goes live at LAB2.

## Tests
`tests/libs/llm/engine/test_normalizer_surface.py` — config shape, registry
resolve, unregistered-raises, `build_normalizer_config` shape + `memory_namespace`.
