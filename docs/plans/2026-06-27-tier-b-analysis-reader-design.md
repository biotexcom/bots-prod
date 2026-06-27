# Tier-B — analysis reader (values + deviations), shared (Design / umbrella)

**Status:** concept (umbrella initiative — decompose into phases) · **Date:** 2026-06-27 · **Parents:** `docs/plans/2026-06-18-lab-system-unified-design.md` + the lab Tier-A pipeline.

> This is a CROSS-PROJECT capability, bigger than one phase. It is recorded here as an umbrella; each sub-phase below gets its OWN design → plan → execute → post-work cycle. Separate from LAB2d (which is Tier-A video routing only).

## Goal

A single intelligent "analysis reader" that, given an uploaded analysis (PDF / photo / the узист's УЗИ заключение / a lab-values table), **extracts the values and flags deviations from the norm** (above / below) — and works **everywhere analyses are submitted**: the lab conduit AND the потенциальные manager surface.

## CRITICAL re-scope (verified in code 2026-06-27) — Tier-B in LAB is ALREADY BUILT

The brains are written FILES, assembled by `scripts/setup_surface.sh`, and the code plumbing is already end-to-end:
- **read_file brain** (`docs/libs/vision/document-reader.md` line 16): analysis form → «per parameter: name · value · unit · the reference printed on the form · a flag (in range / above ↑ / below ↓)». Already extracts deviations.
- **operator brain** (`docs/lab/system/normalizer/lab-operator.md` lines 76, 80-81): «collect the deviations (above/below the printed norm) for the manager … Values and deviations go to the manager only». Already instructed.
- **CODE** (`lab/mcp_tools.py`): `record_analysis` schema already has a `parameters` array with `value/reference/flag` (lines 73-82); `_parameter`/`_decisions` parse them into `SlotDecision(parameters=…)` → stored in `Slot.parameters` (jsonb in `lab_sends.snapshot`). `deviations(snap)` (`lab/models/snapshot.py`) already derives the non-normal ones.

→ **The ONLY missing piece in lab is SHOWING the deviations to the manager — and that is the already-planned LAB3 board.** So there is **no separate "Tier-B lab" phase**: deviation DISPLAY folds into LAB3. The genuinely NEW Tier-B work is **only the потенциальные surface**.

## Why потенциальные is net-new

- **Potential does NOT read analyses at all:** `AnalysesState` (🧪) only tracks the STAGE (appointment / submitted / closed / reschedule). When a manager drops an analysis file, nothing reads it. So Tier-B there is net-new wiring — but it REUSES the existing `read_file` brain (`document-reader.md`) verbatim.
- **The engine pattern already exists and is safe:** the brain runs as a separate Claude CLI session via `ClaudeProcessManager` (spawn per file; `finally: await query.close()` kills the subprocess; `_active.discard()` cleans tracking). Results persist to Postgres as **jsonb** (potential `candidate_events.payload`). Reused verbatim.

## Architecture

- **The shared reader already exists:** `docs/libs/vision/document-reader.md` IS the universal vision reader (assembled by `scripts/setup_surface.sh document_reader`). It already extracts per-parameter value/reference/deviation-flag. Potential does NOT build a new reader — it calls this same `read_file` brain.
- **Invocation = the brain calling MCP** (NOT a new service): `read_file` (Opus vision) to read the document, then a record/store step. The lab operator already does this.
- **OWNER DECISION 2026-06-27 — normalizer = single SMART entry (potential surface).** Instead of a separate deterministic file-drop caller, the **normalizer is the one front door** and `read_file` is ALWAYS one of its MCP tools — the normalizer is smart and DECIDES ITSELF whether to call it. Flow: input (text and/or 1-2 files) → normalizer triages from CHEAP signals (caption/context): a question/note → it answers; looks like an analysis → it calls `read_file`; UNSURE → it asks the manager (cheap, safe guard). **Budget guard — never two vision passes on one file:** "glance" and "deep read" are the SAME single `read_file` call (it classifies «analysis / not» AND extracts in one pass); the decide-to-call is from cheap context, not a separate peek. read-once/dedup + 1-2 files ok / many → batch+cap + per-surface kill-switch all still apply (§budget). Same principle for both smart brains: lab-operator already calls read_file; potential-normalizer gains it here.
- **Storage = jsonb:** lab → `Slot.parameters` inside `lab_sends.snapshot` (already wired); potential → `candidate_events.payload` (new).

## Behavior + when

- **Lab — already built (display = LAB3):** a file dropped in the arrived topic → the operator routes AND extracts values + flags deviations → stored in `Slot.parameters` → `deviations()` derives them. Remaining = SHOW them on the LAB3 board (not a Tier-B phase — it is LAB3's display task).
- **Potential — NEW (this initiative):** a manager drops an analysis file on a contact → call the existing `read_file` brain → extract values + deviations → show the manager what is out of range, persisted in `candidate_events`.

## THE key constraint — token budget ($200/mo Agent-SDK pool)

This is the dominant risk, NOT memory (process lifecycle is already managed). Tier-B reads EVERY analysis EVERYWHERE → many new Claude calls → real token draw on the separate **$200/mo Agent-SDK credit** (per `CLAUDE.md` § Claude budget). The design MUST:
- never re-read the same file (dedup by `file_unique_id` / store the result, read once);
- batch where possible; cap concurrency (existing semaphore pattern);
- keep Tier-B reads to ONE pass per file (one Opus vision read);
- check the "Agent SDK" line in Usage after each surface goes live (lab, then potential);
- have a kill-switch / setting to disable Tier-B per surface if the pool burns too fast.

## Decomposition (corrected)

- **Lab deviation extraction — DONE** (brain + code + storage). No phase needed.
- **Lab deviation DISPLAY — folds into LAB3** (the board already plans to surface `deviations()`). Not a Tier-B phase; tracked under LAB3.
- **TIER-B-POT — потенциальные analysis reader (the ONLY genuinely new Tier-B phase).** New trigger on manager file-drop on a contact → reuse the existing `read_file` brain (`document-reader.md`) → extract values + deviations → show the manager what is out of range → persist to `candidate_events`. New UI + wiring + budget guard + kill-switch. Gets its own design→plan→execute→post-work.

## Level A presentation — owner decision 2026-06-27 (decision-support: bot SUPPLIES, the live doctor DECIDES)

Each УЗИ slot is presented to the doctor/manager so they need not open the raw file. Three cases:
1. **Video + узист conclusion exists** → show the **full conclusion text translated to Russian** directly under the video (the reader already extracts «medical conclusion → verdict/text verbatim + language» per `document-reader.md`; translation via `messaging.md`).
2. **Video only, no conclusion** → **caption the video with what it is** (the УЗИ region: pelvis / thyroid / …). **Depends on LAB2d** (the region must come from `read_file`).
3. **Conclusion document only, no video** → **label the file correctly** (the right analysis type). **Already works today** (the operator reads the бланк and names/slots it).

This is presentation on the doctor surface (MED-DOC) / LAB3 board, built on the already-done Tier-B reading — NOT LAB2d itself (LAB2d only supplies the region for case 2).

**Level Б — PARKED (separate future initiative):** the bot adding its OWN observations from the video and stating agree/disagree with the узист. Needs real УЗИ vision on more frames, a compare step, accuracy guards, and mandatory real-clip validation before it can be trusted. Not built until Level A is trusted and Level Б has its own design + validation.

## Out of scope

- Tier-A routing (which analysis → slot) — already works for documents; video routing = LAB2d.
- Acting on deviations (advice / escalation) — a later concern; Tier-B only EXTRACTS + SHOWS.
- Level Б (bot's own video opinion) — parked (see above).
- Dev parity / disk hygiene — LAB2c.

## Pre-mortem

- Token-pool burn (see §budget) — the main risk; mitigated by read-once + per-surface kill-switch + Usage monitoring.
- Wrong reference ranges (norms vary by sex / trimester — the real ОАК sample shows trimester-specific ESR norms). The reader must use the reference printed ON the document, not a hardcoded table, and flag only against that.
- PII: analysis values are sensitive but logged in full per the project's deliberate exception (names/values OK in logs; never raw bytes — id+size only).
- Cross-project drift: keep ALL shared logic in `libs/`; a `lab/`↔`potential/` import is a rejected change (drift-locked).

## Cycle

This umbrella → the lab side is already built (display = LAB3) → the one new phase is **TIER-B-POT**: write its design when starting it → Plan → Execute → Post-work. No deploy master→main while dependent brains are unwired.
