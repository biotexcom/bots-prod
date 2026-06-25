# Surface registry — surface = data (MED0 D2)

System reference for the `Surface` enum + `SurfaceConfig` registry that lets a new
Claude-driven partner group ship as *config + a brain file*, not a new
`ClaudeProcessManager` subclass.

## Files
- `libs/models/enums.py` — the `Surface` StrEnum (next to `ManagerRole`, so
  `libs/mcp` can import it without crossing the import boundary).
- `libs/services/normalizer_surface.py` — `SurfaceConfig`, the `SURFACES`
  registry, `register_surface`, `surface_config`, `build_document_reader_config`.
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
`"WebSearch"`), `pool` (default vs lab), `memory` (session_store on?).

## Registry
`SURFACES: dict[Surface, SurfaceConfig]`. `register_surface(cfg)` raises on a
duplicate; `surface_config(s)` raises `KeyError` for an unregistered surface.

## What MED0 ships live
ONLY `DOCUMENT_READER`, built by `build_document_reader_config(bundle_dir,
lab_pool)`: `output_language=None`, `tools="default"` (SDK built-in vision so the
reader brain reads the image/PDF directly), `pool=lab_pool`, `memory=False`
(one-shot per file). It is registered inside `DocumentReaderProvider`
(idempotent guard). Later phases add their own rows.

## What is NOT migrated (decision §0.4)
The live `NormalizerProcessManager` / `TreatmentNormalizerProcessManager`
subclasses are deliberately left untouched — they keep running exactly as before.
MED0 only adds the registry + the one document-reader row; migrating the existing
normalizers onto the registry is out of scope.

## setup_surface.sh
`setup_surface.sh <surface>` clones the brain bundle (copies the brain markdown to
`<dir>/CLAUDE.md`, writes a deny-Edit/Write/Bash `settings.json`). MED0 wires only
`document_reader` (cwd = the universal vision reader brain at
`docs/libs/vision/document-reader.md`, authored at LAB2). MED0 does NOT change any
deploy config file — the script exists but is not wired into the deploy build
until the path goes live at LAB2.

## Tests
`tests/libs/services/test_normalizer_surface.py` — config shape, registry resolve,
unregistered-raises.
