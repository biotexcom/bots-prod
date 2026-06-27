# Tier-B — analysis reader (values + deviations), shared (Design / umbrella)

**Status:** concept (umbrella initiative — decompose into phases) · **Date:** 2026-06-27 · **Parents:** `docs/plans/2026-06-18-lab-system-unified-design.md` + the lab Tier-A pipeline.

> This is a CROSS-PROJECT capability, bigger than one phase. It is recorded here as an umbrella; each sub-phase below gets its OWN design → plan → execute → post-work cycle. Separate from LAB2d (which is Tier-A video routing only).

## Goal

A single intelligent "analysis reader" that, given an uploaded analysis (PDF / photo / the узист's УЗИ заключение / a lab-values table), **extracts the values and flags deviations from the norm** (above / below) — and works **everywhere analyses are submitted**: the lab conduit AND the потенциальные manager surface. Today the brain only ROUTES (Tier-A: which analysis → which slot); it never reads the actual values or the doctor's conclusion (Tier-B).

## Why now / what already exists (verified in code)

- **Lab already has the deviation plumbing, unused:** `lab/models/snapshot.py` has `Parameter(name, value, unit, reference, flag: normal|above|below)`, `Slot.parameters`, and a `deviations(snap)` view («every parameter whose flag ≠ normal — surfaced to the manager in LAB3»). The brain just isn't asked to populate it. So Tier-B in lab is mostly a PROMPT + schema change over existing storage.
- **Potential does NOT read analyses at all:** `AnalysesState` (🧪) only tracks the STAGE (appointment / submitted / closed / reschedule). When a manager drops an analysis file, nothing reads it. So Tier-B there is net-new wiring.
- **The engine pattern already exists and is safe:** the brain runs as a separate Claude CLI session via `ClaudeProcessManager` (spawn per file; `finally: await query.close()` kills the subprocess; `_active.discard()` cleans tracking). Results persist to Postgres as **jsonb** (lab `lab_sends.snapshot` / `lab_events.payload`; potential `candidate_events.payload`). Tier-B reuses this verbatim.

## Architecture

- **Shared reader in `libs/`** (monorepo rule: shared code → `libs/`, no cross-project imports). It holds: a common deviation model (value / unit / reference / flag), the "compare to reference → flag above/below" contract, and the prompt fragment that teaches extraction. Both the lab operator and the (new) potential reader consume this one contract.
- **Invocation = the normalizer/brain calling MCP** (NOT a new service): `read_file` (Opus vision) to read the document, then a record tool to store the extracted parameters + deviations. Confirmed this is the existing mechanism.
- **Storage = jsonb:** lab → `Slot.parameters` inside `lab_sends.snapshot`; potential → `candidate_events.payload`.

## Behavior + when

- **Lab (same intake trigger):** a file (video or document) is dropped in the arrived topic → the operator routes (Tier-A) AND extracts values / the узист conclusion + flags deviations → stored in `Slot.parameters` → `deviations()` surfaces to the manager (LAB3 board).
- **Potential (new trigger):** a manager drops an analysis file on a contact → the shared reader reads it → extracts deviations → shows the manager the values / what is out of range, persisted in `candidate_events`.

## THE key constraint — token budget ($200/mo Agent-SDK pool)

This is the dominant risk, NOT memory (process lifecycle is already managed). Tier-B reads EVERY analysis EVERYWHERE → many new Claude calls → real token draw on the separate **$200/mo Agent-SDK credit** (per `CLAUDE.md` § Claude budget). The design MUST:
- never re-read the same file (dedup by `file_unique_id` / store the result, read once);
- batch where possible; cap concurrency (existing semaphore pattern);
- keep Tier-B reads to ONE pass per file (one Opus vision read);
- check the "Agent SDK" line in Usage after each surface goes live (lab, then potential);
- have a kill-switch / setting to disable Tier-B per surface if the pool burns too fast.

## Decomposition (each = its own design→plan→execute→post-work)

1. **TIER-B-1 — shared reader in `libs/` + lab.** Build the `libs/` reader contract (deviation model + extraction prompt + flag logic); wire the lab operator to populate `Slot.parameters`; surface via the existing `deviations()` (and the LAB3 board). Smallest blast radius (plumbing exists). Includes the budget guard (read-once / dedup).
2. **TIER-B-2 — potential (manager surface).** New trigger on manager file-drop; reuse the `libs/` reader; extract + show deviations; persist to `candidate_events`. New UI + wiring; per-surface budget guard + kill-switch.

(Order: TIER-B-1 first — it proves the `libs/` reader cheaply where the storage already exists.)

## Out of scope

- Tier-A routing (which analysis → slot) — already works for documents; video routing = LAB2d.
- Acting on deviations (advice / escalation) — a later concern; Tier-B only EXTRACTS + SHOWS.
- Dev parity / disk hygiene — LAB2c.

## Pre-mortem

- Token-pool burn (see §budget) — the main risk; mitigated by read-once + per-surface kill-switch + Usage monitoring.
- Wrong reference ranges (norms vary by sex / trimester — the real ОАК sample shows trimester-specific ESR norms). The reader must use the reference printed ON the document, not a hardcoded table, and flag only against that.
- PII: analysis values are sensitive but logged in full per the project's deliberate exception (names/values OK in logs; never raw bytes — id+size only).
- Cross-project drift: keep ALL shared logic in `libs/`; a `lab/`↔`potential/` import is a rejected change (drift-locked).

## Cycle

This umbrella → write TIER-B-1 design when starting it → Plan → Execute → Post-work; then TIER-B-2. No deploy master→main while dependent brains are unwired.
