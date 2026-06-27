# LAB2d — УЗИ slotting brain (video routing) (Design)

**Status:** scoped (Design) · **Date:** 2026-06-27 · **Parent:** `docs/plans/2026-06-18-lab-system-unified-design.md` · **Follows:** LAB2b (video intake, shipped) + LAB2c (dev parity, designed).

> Consolidated from the LAB2b post-work review + this session's brainstorm. Closes the two slotting-correctness findings deferred from LAB2b post-work. Scope is deliberately small: bring the raw-VIDEO path up to the (already-working) document path for ROUTING only — NOT reading values (that is the separate Tier-B initiative, `2026-06-27-tier-b-analysis-reader-design.md`).

## Goal

Make a raw УЗИ **video** clip route as reliably as a УЗИ **document** already does. Today a PDF/photo УЗИ заключение already works through the normal photo path: the operator reads «УЗД матки», fills the `us_pelvis` slot, `is_form=true`, accepted. The video path (LAB2b) is rougher. LAB2d fixes three brain/rules gaps for video. **Tier-A only — which УЗИ → which slot. No values/deviations.**

## Background (verified in code — the brains are already written + script-assembled)

- The panel already has SPECIFIC УЗИ sub-slots (`lab/features/board/panels.py`): `us_pelvis`, `us_abdomen`, `us_kidneys_bladder`, `us_thyroid`, `us_breast` (+ `us_pelvis_afc` donor). These map 1:1 to the real УЗИ forms (`reference_uzi_delivery_forms`).
- **The operator brain already mandates video→specific slot:** `docs/lab/system/normalizer/lab-operator.md` line 71 — «a video is matched to the SPECIFIC ultrasound type(s) it shows … NEVER a generic ultrasound». The brain is a FILE assembled by `scripts/setup_surface.sh lab_operator` → `lab-operator/CLAUDE.md`. So the BEHAVIOUR is already written — LAB2d is about the wiring it depends on, not teaching the operator.
- **The real brain gap:** the operator is DENIED `Read` (`setup_surface.sh` settings → it never sees frames itself) and gets everything via `read_file`. But `read_file`'s brain `docs/libs/vision/document-reader.md` line 25 returns for a video **only** «is this an ultrasound? yes/no» — NOT the region. So the operator physically cannot pick `us_*` for a video. This is the core fix.
- `record_analysis` (`lab/mcp_tools.py`) has `is_ultrasound` OPTIONAL and `is_form` REQUIRED; `apply_slotting` (`lab/services/slotting.py`) gate fires only on an explicit `is_ultrasound=False`, and `file_kind` is never passed in.

## The fixes (video path only)

### 1. Teach `read_file` to report the УЗИ region for a video (the brain gap)
Edit `docs/libs/vision/document-reader.md`: for an **ultrasound video**, return not just yes/no but the **region(s) it shows** (pelvis / abdomen / kidneys+bladder / thyroid / breast) — or «ultrasound, region unclear» when the frames don't reveal it. Then the operator (already instructed to slot the specific type) has the input it needs. Re-run `setup_surface.sh document_reader` to rebuild the bundle. **If the region is unclear → the operator does NOT guess (reject / re-ask)** rather than mis-slot. Real-clip accuracy is confirmed at the LAB2b acceptance (opt-in `-m vision` with a real montage fixture).

### 2. Deterministic УЗИ gate (close the model-omission bypass) — CODE
Belt-and-suspenders, owner-chosen:
- Make `is_ultrasound` a **REQUIRED** field of `record_analysis` (the operator must always answer) — owner's preferred lever.
- AND thread `file_kind` into `record()` / `apply_slotting` so CODE knows it is a video and rejects when `is_ultrasound is not True` (covers `False` AND a still-omitted `None`). CODE stays the authority, honoring the slotting docstring.

### 3. `is_form` must not gate the raw VIDEO — CODE
A clip is not a paper form. For `file_kind == "video"`, CODE skips the `is_form` check (the УЗИ gate already established the content is right). For DOCUMENTS `is_form` stays — a PDF заключение IS a form (`reference_uzi_delivery_forms`).

## File map (Execute)

| Path | Change |
|---|---|
| `docs/libs/vision/document-reader.md` | video → report the УЗИ region(s), not just yes/no (the brain gap); rebuild via `setup_surface.sh document_reader` |
| `lab/mcp_tools.py` | `is_ultrasound` → REQUIRED in `_RECORD_SCHEMA`; thread `file_kind` to `record()` |
| `lab/services/slotting.py` | `apply_slotting` takes `file_kind`; deterministic video gate (`is_ultrasound is not True` → reject); skip `is_form` when video |
| `lab/services/lab_intake_service.py` | pass `file_kind` into the record path |
| tests | gate deterministic (video w/ omitted is_ultrasound → reject); is_form irrelevant for video; document path unchanged; property test |
| `docs/lab/intake.md` + `system/intake.md` | finalize the video slotting behaviour |

## Out of scope

- Reading values / узист conclusion / deviations → **Tier-B** (separate initiative).
- УЗИ documents (already work).
- Infra (dev parity / disk) → LAB2c.

## Pre-mortem

- Region-from-raw-video may be ambiguous (a clip often doesn't show which organ). Mitigation: reject-if-unclear + acceptance on real clips; if too unreliable, the fallback is "video УЗИ accepted as generic, manager assigns the slot" — decide at acceptance, do not silently mis-slot.
- Making `is_ultrasound` required must not break the DOCUMENT path: a УЗИ-PDF answers `true`, a blood test answers `false` — coherent for all files (so required-for-all is fine).

## Cycle

Design (this doc) → Plan → Execute → Post-work. No deploy master→main.
