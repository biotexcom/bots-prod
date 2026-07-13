# conveyor-2-lab-enrich (ф3) — Plan

Zero-context TDD plan. Executor: `dev-execute` (NOT a superpowers subagent — subagents
FORBIDDEN in the cycle). Spec of record: `2026-07-13-conveyor-2-lab-enrich-design.md`
(the phase design; §3 = change list, §4 = detail, §5 = risks). Parent design
`2026-07-09-conveyor-2-doctor-design.md` survives until ф9.

**Done-gate:** `pytest tests/` GREEN (full suite, ~30 s, `-n auto`) + `/lint` clean.
**NOT deployed** — the whole conveyor-2 waits for the owner's big-bang (cherry-pick to
prod is blocked by the apps-move; ф3 inherits this).

---

## Context briefing

**Architecture.** ф1 built the lab intake/slotting spine. A file dropped in a girl's
lab topic → `LabIntakeService.intake_file` (fire-and-forget) → the lab-operator BRAIN
reads it (`read_file`) and calls the `record_analysis` MCP tool → the pure CODE rulebook
`apply_slotting` decides accept/reject and writes the `Slot` onto the immutable
`LabSnapshot` (stored as `lab_sends.snapshot jsonb`). When every slot is filled the brain
calls `mark_collected` → `LabIntakeService._report_collected` fires the reverse
`CandidateLabSink.analyses_collected(...)` port, which writes a `candidate_events` row on
the girl's card. The potential side folds that event in `compute_analyses` →
`AnalysesState` → `track_b_analyses_line` renders the 🟢 analyses line + a
`<blockquote expandable>` accordion carrying the deviations block.

**ф3 enriches the LAB side** so the collected set is doctor-ready and the manager sees
УЗИ findings: store the ultrasound verdict text on the slot, fix the program panels
(remove fluorography, add анкета, use the antral-follicle pelvic variant for donors),
verify the blood group from the lab form, and render a `⚠️ УЗИ` line inside the EXISTING
deviations block. Plus four ф2 capture-store residuals the owner folded in (they touch
only `brain_dialogs`, never the live lab UI).

**Stack.** Python 3.13, Pydantic v2 (frozen models), asyncpg (raw `$1` SQL, no ORM),
Dishka DI, aiogram 3.x. Bilingual UI via `libs.core.i18n._t(ru, uz)`. Tests: pytest +
pytest-asyncio auto mode, `-n auto` xdist, per-worker Postgres.

**READ FIRST (executor):**
- `2026-07-13-conveyor-2-lab-enrich-design.md` in FULL — §4 has the per-change detail this
  plan implements; §5 the risks each task tests against.
- `.claude/rules/database.md` §20 (additive JSONB — old snapshots parse via defaults),
  `.claude/rules/timezone.md` (`business_today()`/`now_tashkent()` only),
  `.claude/rules/error-handling.md` (§4 retry, §5 degradation), `.claude/rules/logging.md`
  (100% behavioural capture, stable snake_case events),
  `.claude/rules/dependency-injection.md` §15 (capture recorder), `.claude/rules/handlers-potential.md`
  §40 (canonical payload keys).

**Global constraints (exact values).**
- NO DB migration. `Slot`/`PanelItem`/`SlotDecision`/`Deviation` gain additive fields only;
  snapshots ride `lab_sends.snapshot jsonb`, events ride `candidate_events.payload jsonb`;
  `contacts.blood_type` + `candidate_events` already exist. Migration-count test
  `tests/libs/test_migrate_fresh_db.py:77` (`applied == 37`) MUST stay 37 — a task that adds a
  `db/migrations/**` file is WRONG.
- Monorepo boundary: `apps/potential` MUST NOT import `apps/lab`. Every lab→manager fact
  crosses via the `CandidateLabSink` port payload only (`libs/lab_link` imports stdlib/typing
  ONLY, drift-locked). The RU УЗИ region label is read on the LAB side (`panels.py`) and
  TRAVELS in the payload.
- Plan ≤16 tasks (this plan: 14).
- Bilingual: every manager-facing string via `_t(ru, uz)`; a `finding` УЗИ line is
  form-verbatim medical text — the SAME string both langs (mirrors the existing numeric
  `deviation_line`).

**Out of scope.** Doctor-side delivery/packs/video re-upload (ф4/ф7); doctor groups/topics/
verdict (ф4/ф5); vision reading of анкета fields (pages travel as images); any parent §4.x
redesign; deployment.

### §2 Skill audit trail (read / skip + proof)

**Always-read (read in full this session):**
- `error-handling-patterns` — READ. Blood hook + capture close paths: narrow catches
  (`asyncpg.PostgresError`/`InterfaceError`/`ConnectionError`/`TimeoutError` swallowed,
  bug propagates), log-OR-raise, `from e`. Confirms the existing `_report_collected`
  pattern the blood hook mirrors.
- `structured-logging` — READ. New stable events (`lab_blood_type_verified`,
  `lab_sink_blood_written`) snake_case; PII rule note: this repo logs name/phone in full
  (logging.md §2), but a blood group value is neither secret nor PII-restricted — logged.
  No f-strings in events.
- `python-testing-strategies` — READ. Unit for pure logic (`apply_slotting` seatbelt,
  `_parse_deviations`, `finding_entries`), integration (real Postgres) for the sink
  adapter, AsyncMock at the sink boundary for `record()`.
- `python-idioms` — READ (applied per line: guard clauses, `StrEnum`/`Literal` for closed
  sets, frozen dataclasses, `frozenset` constants, `| None` over sentinels).
- `dry` — READ (SKILL cards). Every touch-point is an existing catalog component
  (`libs.llm.capture.model`/`recorder`, `apps.lab.features.board.*`); registry key
  `(surface, dialog_key)` is a DOCUMENTED extension point → Variant A widens it, and the
  `model`/`recorder` cards MUST be updated in the SAME commit (CLAUDE.md standing exception
  3). Reuse verdict = **extend** (design probe: 0 duplicate families in-area).

**File-Map (read/skip with proof):**
- `postgres-patterns` — READ (SQL). The blood hook writes `UPDATE call_bot.contacts SET
  blood_type=$1 WHERE id=$2` + an idempotent `candidate_events` INSERT — `$1` params, no
  interpolation, SELECT-then-skip idempotency (existing `_write_milestone` pattern).
- `async-python-patterns` — READ. Carry-in 2 is a `drain_pending_streams()` ordering fix
  at lifespan shutdown; recorder consumer tasks + fire-and-forget streams — confirm the
  await-before-close ordering.
- `python-layered-architecture` — SKIP (no new module/layer; all changes EXTEND existing
  modules in place — verified: reuse verdict = extend). Boundary rule enforced by the port
  (covered above), not a placement decision.
- `python-design-patterns` — SKIP (no new abstraction/class hierarchy; `Deviation.kind` is
  a discriminator FIELD on an existing frozen dataclass, not a new type family).
- `telegram-features` — SKIP (no new handler/keyboard/FSM/webhook; the УЗИ line is text
  rendered into an existing accordion; the capture close-site edits touch no aiogram surface).
- `postgres-patterns` migrations — N/A (no migration, proven above).
- `redis-patterns` — SKIP (no new Redis state).
- `fastapi-patterns` — SKIP (no api/ route).
- `test-quality` (mutation/property) — READ-note: the seatbelt + parser are business logic;
  their tests parametrize edge cases (afc_present True/False/None; finding entry missing
  `kind`). Not a full mutation pass (Post-work owns that).
- `python-performance` — SKIP (no hot-path change; same locked-transaction path, one extra
  post-commit sink call).
- `docker-patterns` / `docker-networking-images` — SKIP (no deployment/compose change).
- `context7` — N/A (no new external library/API; all deps internal + already-installed
  Pydantic/asyncpg whose surface this repo already exercises).
- `tighten-types` / `try-except` — deferred to Execute (audit skills run on written code).

### External-API verification ledger
N/A — ф3 names NO new external library/SDK/API. Every dependency is internal and already
exercised in this repo (Pydantic frozen models, asyncpg `$1` SQL, aiogram render). No
`context7` probe required (the §2 LAW's verify-don't-recall applies to external/volatile
facts; there are none here). Internal-fact citations are inline per task (file:line).

---

## Norms & Safeguards

- **Naming.** Slot-id constants `AFC_SLOT_ID = "us_pelvis_afc"`, `ANKETA_SLOT_ID = "anketa"`,
  `BLOOD_SLOT_ID = "blood_group_rh"` (module constants in `panels.py`). New enum members are
  UPPER_SNAKE with lower-snake values (persisted analytics keys — NEVER rename in place).
  Concept names follow the glossary: `finding_entries` (build a view), `blood_type_verified`
  (event verb).
- **Typing.** Closed sets → `Literal`/`StrEnum` (never bare `str`): `Deviation.kind:
  Literal["numeric", "finding"]`. New Slot/SlotDecision/Deviation/PanelItem fields carry
  explicit types + defaults (JSONB-additive). `mypy --strict` first time — no `Any`, no
  bare generics. `registry_key -> tuple[str, int, int]`.
- **Logging.** Every new decision path emits a stable snake_case event at INFO. New events:
  `lab_blood_type_verified` (hook fired), `lab_sink_blood_written` (adapter wrote), plus the
  existing `lab_analysis_recorded` carries the verdict already. A finding rendered needs no
  new event (it rides the existing `analyses_collected` fold).
- **Errors.** The blood hook mirrors `_report_collected`: narrow infra catch
  (`asyncpg.PostgresError`, `asyncpg.InterfaceError`, `ConnectionError`, `TimeoutError`) →
  `logger.exception` + swallow (best-effort, like the collected report); a bug propagates.
  The pure `apply_slotting` stays I/O-free.
- **Invariants that must never break.**
  1. `apply_slotting` is PURE (no I/O) — the AFC seatbelt is a code branch, not a model call.
  2. Determinism: every accept/reject/close/blood decision stays in CODE; the model supplies
     only judgment (`afc_present`, `blood_type` value, `has_finding`, `conclusion` text).
  3. Old JSONB parses unchanged (Pydantic defaults) — no migration, no backfill.
  4. `potential` never imports `panels.py` — the RU label rides the sink payload.
  5. Capture open-key == close-key including `operator_id` (Variant A) — a mismatch leaks a
     dialog open forever.
  6. A УЗИ бланк without its required content (donor follicle count) does NOT silently close
     its slot.

---

## Clarify log (must end with NOTHING open)

| # | Ambiguity | Resolution |
|---|---|---|
| C1 | Which panels carry the AFC pelvic slot? | DONOR (already `us_pelvis_afc`, probe-confirmed) + SURROGATE_DONOR (currently `us_pelvis` — must SWAP). SURROGATE (non-donor) KEEPS `us_pelvis` (she does not donate eggs). Design §4.6. |
| C2 | SURROGATE_DONOR is built by spreading `_SURROGATE` (which has `us_pelvis`). How to swap only there? | Rebuild `_SURROGATE_DONOR` with a comprehension replacing the pelvic item: `us_pelvis` → `us_pelvis_afc` in the spread, not in `_SURROGATE` itself (Task 1). Probe-confirmed `SUR_DONOR pelvic ids == ['us_pelvis']`. |
| C3 | Is анкета an `ultrasound` or `analysis` kind? | A DOCUMENT: new `_doc()` helper, `kind="analysis"`, `is_document=True`. So the ultrasound-count tests (SUR=5, DON=2) are UNAFFECTED. Design §4.2/§4.6. |
| C4 | Post-change panel counts? | SUR 33→34 (+анкета). SUR_DONOR 36→36 (−fluoro, +анкета, pelvic swap net 0). DON 11→11 (−fluoro, +анкета). Probe-confirmed pre-values 33/36/11. |
| C5 | Where does the finding RU `label` come from without a boundary break? | `finding_entries(snap)` (in `snapshot.py`, lab side) looks up `PanelItem.label_ru` via `panel_items(snap.program)` and puts it in the payload dict. `potential` reads it off the payload. Design §4.4. |
| C6 | Does the blood hook need the filled-this-call info? | Yes. `record()` already computes filled-this-call slots (`slot.filled and slot.file_id == inp.file_id`). The hook checks: any such slot has `panel_item == BLOOD_SLOT_ID` AND the operator supplied a valid `blood_type` → fire sink. Design §4.5. |
| C7 | Where is `blood_type` validated? | In the TOOL layer (`_run_record`): re-validate against `BloodType` members; unknown/garbage → dropped to `None` (mirrors the `_parameter` confidence re-validation, `mcp_tools.py:157`). `record()` receives an already-valid `str | None`. Design §4.3. |
| C8 | Carry-in 3 (`_close_capture` single source) — which task? | Folded into Task 11 (Variant A) — both edit the same close path (`_close_capture` + `close_for`); keeping them together guarantees open-key == close-key. Carry-ins 2 (drain) + 4 (drift-lock) are Task 12. (Design §3 grouped 2+3+4; this plan moves 3 next to Variant A for mechanical coherence — same reason, cleaner diff.) |
| C9 | Does `_report_collected` fire per-slot or once? | Once, at `mark_collected`, over the WHOLE snapshot — findings ride the collected report (a finding is on a filled slot). No new fire point for findings. Design §4.4. |
| C10 | `leave_claude_surface` has no `DialogMeta` — how does it build the Variant-A key? | It gains an `operator_id` param and builds `(surface.value, tid, operator_id)`. For manager surfaces `dialog_key == initiator_id == tid` so callers pass `operator_id=tid`; for the lab dialog the presser `cb.from_user.id` == the typer/initiator (FSM is per-user-in-topic, so only the initiator can reach the confirm/cancel handler). Verified: `handlers.md` §8 FSMStrategy.USER_IN_TOPIC; lab open sets `initiator_id=msg.from_user.id` (`apps/lab/features/dialog/handlers.py:176`). |

Nothing open.

---

## Task graph (order by dependency; `[P]` = independent)

```
T1 Panels (constants, PanelItem fields, edits, drift-lock, count-tests)  ─┐
T2 Slot УЗИ storage  ────────────────────────────────────────────────────┤
T4 FileVerdict.MISSING_FOLLICLE_COUNT + status line  ────────────────────┤
T3 finding_entries view            (needs T1 label_ru + T2 fields)        │
T5 Slotting rulebook: УЗИ store + AFC seatbelt + анкета  (needs T1,T2,T4) │
T6 record_analysis schema + _run_record threading      (needs T2,T5)      │
T7 [P] Sink port + adapter blood_type_verified + EventType                │
T8 Blood hook fire point in record()                    (needs T6,T7)     │
T9 Sink collected payload carries finding entries       (needs T3)        │
T10 [P] Deviation kind + parser + render (potential side; consumes payload)│
T11 [P] Capture Variant A + single-source close  (carry-ins 1+3)          │
T12 [P] Capture shutdown drain + per-tool drift-lock (carry-ins 2+4)      │
T13 lab-operator brain rules  (dev-ai-brain)            (needs T5,T6 fields)│
T14 Knowledge-sync: lab system spec + manager skill     (last)            ─┘
```

Each task: write the failing test(s) IN FULL → run → expect FAIL → minimal impl → run →
expect PASS → `/lint` the touched files → commit. Run command for a single module is
`pytest <path> -q`; the DONE-gate before the hand-off is `pytest tests/`.

---

## T1 — Panels: slot-id constants, `PanelItem` fields, fluoro removal, анкета, AFC swap

**Files:** `apps/lab/features/board/panels.py`, `tests/apps/lab/features/board/test_panels.py`,
`tests/apps/lab/features/board/test_render.py` (line 33/34 count assertions),
`tests/apps/lab/scenarios/test_lab_board_e2e.py:224` (SURROGATE count),
NEW `tests/apps/lab/features/board/test_panel_special_slots_drift.py` (§5.1 drift-lock).

**Consumes/produces.** Produces the module constants `AFC_SLOT_ID`/`ANKETA_SLOT_ID`/
`BLOOD_SLOT_ID` (imported by `snapshot.py` T3, `slotting.py` T5, `lab_intake_service.py`
T8) and `PanelItem` gains `label_ru: str` + `is_document: bool = False`.

**TDD steps.**
1. Update `test_panels.py`: keep `test_surrogate_has_five_distinct_ultrasound_slots` (still 5,
   still includes `us_pelvis`). Extend `test_donor_has_two_ultrasound_slots` unchanged
   (`{us_pelvis_afc, us_breast}`). ADD `test_surrogate_donor_pelvic_is_afc_variant`:
   `assert AFC_SLOT_ID in {i.id for i in panel_items(LabProgram.SURROGATE_DONOR)}` and
   `assert "us_pelvis" not in {…}`. ADD `test_all_programs_carry_anketa`: for every
   `LabProgram`, `ANKETA_SLOT_ID in {i.id for i in panel_items(p)}`, and the anketa item has
   `is_document is True`, `kind == "analysis"`. ADD `test_fluorography_gone`: for every
   program, `"fluorography" not in {i.id …}`. ADD `test_every_item_has_label_ru`: every item's
   `label_ru` is a non-empty str.
2. Update the count assertions: `test_render.py:33` `== 33` → `== 34`; `:34` stays `== 36`;
   `test_lab_board_e2e.py:224` `(LabProgram.SURROGATE, 33)` → `34`.
3. NEW drift-lock `test_panel_special_slots_drift.py` (§5.1): assert
   `{p for p in LabProgram if AFC_SLOT_ID in ids(p)} == {DONOR, SURROGATE_DONOR}` and
   `{p for p in LabProgram if ANKETA_SLOT_ID in ids(p)} == set(LabProgram)` and
   `{p for p in LabProgram if BLOOD_SLOT_ID in ids(p)} == {SURROGATE, SURROGATE_DONOR, DONOR}`
   (all three carry blood). Guards a future panel edit that drops a special slot.
4. Run `pytest tests/apps/lab/features/board/test_panels.py tests/apps/lab/features/board/test_render.py -q`
   → **expect FAIL** (constants/fields/`us_pelvis_afc` in SUR_DONOR/анкета absent — probe-proven).
5. Implement in `panels.py`:
   - Add `label_ru: str` and `is_document: bool = False` to the `PanelItem` frozen dataclass.
   - Extend `_a`/`_us` to take `label_ru` (positional after display); add
     `_doc(slot_id, display, label_ru)` → `PanelItem(id, display, kind="analysis", label_ru=…,
     is_document=True)`. Fill `label_ru` for EVERY existing item (RU medical term).
   - Module constants: `AFC_SLOT_ID = "us_pelvis_afc"`, `ANKETA_SLOT_ID = "anketa"`,
     `BLOOD_SLOT_ID = "blood_group_rh"`.
   - `_DONOR`: remove the `fluorography` item; append `_doc("anketa", "Anketa", "Анкета")`.
   - `_SURROGATE`: append `_doc("anketa", "Anketa", "Анкета")`.
   - `_SURROGATE_DONOR`: build as
     `(*(_us(AFC_SLOT_ID, "Kichik tos UZI + antral follikulalar soni", "УЗИ малого таза + подсчёт антральных фолликулов") if i.id == "us_pelvis" else i for i in _SURROGATE), _a("amh", "AMG (AMH)", "АМГ"), _a("infection_smears", "Infeksiyalarga surtmalar", "Мазки на инфекции"))` — NO fluorography, anketa inherited from `_SURROGATE`, pelvic swapped to AFC.
6. Run same → **expect PASS**. `/lint` `panels.py` + the 3 test files (≤88 cols; the
   comprehension line above wraps).
7. **DoD:** `panel_items(SURROGATE_DONOR)` pelvic id == `us_pelvis_afc`; counts 34/36/11; no
   `fluorography` anywhere; every item `label_ru` non-empty; drift-lock green.
   Commit: `feat(ф3 lab-enrich): panels — slot-id constants, label_ru, анкета, AFC donor pelvic, drop fluorography`.

**Risk/rollback.** Count drift into other card-render tests → grep run in T1 step 4 catches
them (only `test_render.py`/`test_lab_board_e2e.py` hardcode counts, verified). Rollback:
revert `panels.py` (additive, no persisted state).

---

## T2 — `Slot` УЗИ storage fields (change 1)

**Files:** `apps/lab/models/snapshot.py`, `tests/apps/lab/models/test_snapshot.py`.

**Produces.** `Slot` gains `conclusion: str | None = None`, `recommendation: str | None =
None`, `has_finding: bool = False` (JSONB-additive; old snapshots parse via defaults —
database.md §20).

**TDD steps.**
1. Add `test_slot_uzi_fields_default_and_roundtrip` to `test_snapshot.py`: a `Slot(panel_item="x")`
   has `conclusion is None`, `recommendation is None`, `has_finding is False`; and a
   `LabSnapshot` model-dumped then re-validated WITHOUT the new keys (simulating an old jsonb)
   parses with the defaults. Build the "old jsonb" by dumping a snapshot and `del`-ing the
   three keys from each slot dict before `LabSnapshot.model_validate`.
2. Run `pytest tests/apps/lab/models/test_snapshot.py -q` → **expect FAIL** (`conclusion`/
   `has_finding` absent — probe-proven `Slot has conclusion? False`).
3. Implement: add the three fields to `Slot` (frozen Pydantic) with the defaults above +
   a one-line comment citing database.md §20 (matches the existing `ref_version` provenance
   comment style).
4. Run → **expect PASS**. `/lint` both files.
5. **DoD:** `Slot(panel_item="x").has_finding is False`; a dict missing the three keys still
   validates. Commit: `feat(ф3 lab-enrich): Slot +conclusion/recommendation/has_finding (JSONB-additive)`.

---

## T4 — `FileVerdict.MISSING_FOLLICLE_COUNT` + per-file reply line (change 5)

**Files:** `apps/lab/models/enums.py`, `apps/lab/features/board/templates.py`,
`tests/apps/lab/features/board/test_templates.py` (or `test_intake_render.py` — wherever the
`status_line`-totality/coverage test lives; grep `_STATUS_LINES` / `for … FileVerdict`).

**Produces.** `FileVerdict.MISSING_FOLLICLE_COUNT = "missing_follicle_count"` + its
`_STATUS_LINES` entry (bilingual, hard-UZ on screen per the file's convention). Consumed by
T5 (the seatbelt returns this verdict).

**Ordering.** Before T5 (T5's seatbelt returns this member; a missing `_STATUS_LINES` entry
fails the coverage test that walks `FileVerdict`).

**TDD steps.**
1. Add `test_status_line_missing_follicle_count` to the templates test: `BoardTemplates.status_line(
   FileVerdict.MISSING_FOLLICLE_COUNT)` returns a non-empty UZ line asking to add the antral-
   follicle count. (The existing coverage test that asserts `_STATUS_LINES` is total over
   `FileVerdict` will ALSO go red the moment the enum member is added without a line — that is
   the drift-lock; do not remove it.)
2. Run the templates test → **expect FAIL** (member absent — probe-proven).
3. Implement: add the enum member (value `"missing_follicle_count"`, comment: donor pelvic
   бланк with no antral-follicle count — slot NOT closed) and its `_STATUS_LINES` entry:
   `_t(ru="⚠️ Нет подсчёта фолликулов", uz="⚠️ Follikulalar soni yo'q — узиста dopishing")`
   (keep the UZ wording Latin-only; owner may refine at brain-eval time).
4. Run → **expect PASS**. `/lint`.
5. **DoD:** `status_line(MISSING_FOLLICLE_COUNT)` non-empty; coverage test green.
   Commit: `feat(ф3 lab-enrich): FileVerdict.MISSING_FOLLICLE_COUNT + reply line`.

---

## T3 — `finding_entries(snap)` derived view (change 6, lab half)

**Files:** `apps/lab/models/snapshot.py`, `tests/apps/lab/models/test_snapshot.py`.
**Depends:** T1 (`PanelItem.label_ru`), T2 (`Slot.has_finding`/`conclusion`).

**Produces.** `finding_entries(snap: LabSnapshot) -> list[dict[str, object]]` — for every
FILLED slot with `has_finding is True`, emit `{"kind": "finding", "panel_item":
slot.panel_item, "label": <PanelItem.label_ru>, "finding_text": slot.conclusion or ""}`. The
label is resolved via `panel_items(snap.program)` (a `{item.id: item.label_ru}` map) so the
RU term stays lab-domain and travels in the payload. Consumed by T9.

**TDD steps.**
1. Add `test_finding_entries_emits_only_flagged_filled_slots`: build a snapshot with three
   slots — one filled `has_finding=True conclusion="аденомиоз матки"`, one filled
   `has_finding=False`, one unfilled. Assert `finding_entries(snap)` == a single dict with
   `kind="finding"`, the flagged slot's `panel_item`, its `label` from the panel's `label_ru`,
   and `finding_text="аденомиоз матки"`. Add `test_finding_entries_empty_when_no_findings`
   (clean panel → `[]`).
2. Run → **expect FAIL** (`finding_entries` undefined → ImportError/AttributeError — trivially
   red; new symbol).
3. Implement `finding_entries` in `snapshot.py` next to `deviations`: build
   `labels = {i.id: i.label_ru for i in panel_items(snap.program)}`; comprehension over
   `snap.slots` filtered on `slot.filled and slot.has_finding`; `label=labels.get(slot.panel_item, "")`.
4. Run → **expect PASS**. `/lint`.
5. **DoD:** a `has_finding` slot yields one finding dict with the RU label; a clean panel yields
   `[]`. Commit: `feat(ф3 lab-enrich): finding_entries derived view (label rides lab side)`.

---

## T5 — Slotting rulebook: УЗИ store + AFC seatbelt + анкета multi-page (change 2)

**Files:** `apps/lab/services/slotting.py`, `tests/apps/lab/services/test_slotting.py`.
**Depends:** T1 (constants), T2 (Slot fields), T4 (verdict).

**Produces.** `SlotDecision` gains `conclusion: str | None = None`, `recommendation: str |
None = None`, `has_finding: bool = False`, `afc_present: bool = True` (default True → non-
pelvic slots unaffected). `apply_slotting`:
- stores the four УЗИ fields onto the filled slot at the existing `slot.model_copy(update=…)`
  site (alongside `analysis_name`/`parameters`);
- **AFC seatbelt** (design §4.2): when a decision targets `AFC_SLOT_ID` and
  `decision.afc_present is False`, return `FileVerdict.MISSING_FOLLICLE_COUNT` and DO NOT close
  the slot. Placed AFTER the existing judgment gates (duplicate/unreadable/ultrasound/is_form/
  name/panel/freshness) so a foreign/stale/unreadable file still rejects first; fires only on a
  would-be-valid pelvic donor fill.
- **Анкета multi-page** (design §4.2): a fill targeting an already-filled `is_document` slot
  (looked up via `panel_items(snapshot.program)` → the item's `is_document`) with a DIFFERENT
  `file_id` is ACCEPTED and appended (skip the `_is_newer` date-replace branch for document
  slots — anketa pages have no `form_date` and legitimately repeat). The J2 same-`file_id`
  idempotency still no-ops.

**TDD steps.**
1. Add to `test_slotting.py`:
   - `test_afc_seatbelt_blocks_donor_pelvic_without_count`: DONOR snapshot, a decision on
     `AFC_SLOT_ID` with `afc_present=False`, otherwise-valid input → verdict
     `MISSING_FOLLICLE_COUNT`, the `us_pelvis_afc` slot stays `filled is False`, and exactly
     one `FileTrail` entry is appended (the file is never lost).
   - `test_afc_present_true_closes_slot`: same but `afc_present=True` → `ACCEPTED`, slot filled.
   - `test_uzi_fields_stored_on_filled_slot`: a decision carrying `conclusion="аденомиоз"
     has_finding=True` → the filled slot has those values.
   - `test_anketa_second_page_accepted_not_duplicate`: fill `ANKETA_SLOT_ID` with file_A →
     ACCEPTED; fill again with file_B (different id, both undated) → ACCEPTED (not `DUPLICATE`),
     slot stays filled.
   - `test_afc_seatbelt_after_foreign_gate`: a foreign file targeting `AFC_SLOT_ID` with
     `afc_present=False` and `name_match=False` → `REJECTED_FOREIGN` (the seatbelt does NOT
     shadow the earlier gate).
2. Run `pytest tests/apps/lab/services/test_slotting.py -q` → **expect FAIL** (fields/branches
   absent).
3. Implement in `slotting.py`: add the four `SlotDecision` fields; in the per-decision loop,
   BEFORE the newer/duplicate handling for a targeted `AFC_SLOT_ID` decision with
   `afc_present is False` → `return reject(FileVerdict.MISSING_FOLLICLE_COUNT)` (via the local
   `reject` closure, so a trail entry is appended and no slot mutates). For document slots,
   branch the `_is_newer` guard: `is_doc = panel_items(...)[panel_item].is_document`; when
   `is_doc` and the new `file_id != slot.file_id`, accept+append (skip the date compare). Add
   the four УЗИ fields to the `slot.model_copy(update={…})`. Keep `apply_slotting` PURE (no
   I/O) — the noqa `C901` already present may need `PLR0912`; if complexity trips ruff, extract
   a small `_document_slot_ids(snapshot)` helper.
4. Run → **expect PASS** + `/lint`.
5. **DoD:** donor pelvic without count → `MISSING_FOLLICLE_COUNT`, slot open; with count →
   ACCEPTED; anketa page 2 accepted; УЗИ text stored; foreign gate still wins.
   Commit: `feat(ф3 lab-enrich): slotting — УЗИ storage, donor AFC seatbelt, анкета multi-page`.

**Risk.** Seatbelt string-keying on `AFC_SLOT_ID` (§5.1 High) — mitigated by the module
constant + T1 drift-lock. Anketa "accept every page" reopens the duplicate-scare edge (§5.6) —
accepted: J2 same-file_id still no-ops, only DIFFERENT file_ids append.

---

## T6 — `record_analysis` schema + `_run_record` threading (change 3)

**Files:** `apps/lab/mcp_tools.py`, `tests/apps/lab/` (add `test_mcp_tools.py` or extend the
existing mcp-tools test — grep `_run_record`/`_decisions`).
**Depends:** T2, T5.

**Produces.** `_RECORD_SCHEMA` gains optional `conclusion`, `recommendation`, `has_finding`
(bool), `afc_present` (bool) inside each slot item, and a top-level `blood_type` (string).
`_decisions` threads the four УЗИ fields into `SlotDecision`. `_run_record` validates
`blood_type` against `BloodType` (unknown/garbage → `None`) and passes it to `service.record(
…, blood_type=…)`. Schema `required` UNCHANGED (all new fields optional — a blood-test document
answering none of them slots exactly as today).

**TDD steps.**
1. Add tests:
   - `test_decisions_thread_uzi_fields`: `_decisions([{ "panel_item":"us_pelvis_afc",
     "analysis_name":"УЗИ", "conclusion":"аденомиоз", "has_finding":True, "afc_present":True }])`
     → one `SlotDecision` with those values.
   - `test_blood_type_valid_passes_through`: a `_run_record`-level helper (extract
     `_valid_blood_type(raw) -> str | None`) returns `"II+"` for `"II+"`, `None` for `"XYZ"`/
     `""`/`"Не знаю"` (UNKNOWN excluded — the hook fires only on a real group). Parametrized.
   - `test_run_record_passes_blood_type_to_service` (AsyncMock `LabIntakeService.record`):
     assert `record` was called with `blood_type="I-"` when args carry it, `blood_type=None`
     when absent.
2. Run → **expect FAIL** (fields not threaded; `_valid_blood_type` undefined).
3. Implement: extend `_RECORD_SCHEMA` (additive optional props); extend `_decisions` to read
   the four УЗИ keys (`bool(slot.get("has_finding"))`, `slot.get("conclusion")` → `str | None`,
   same for recommendation, `afc_present` defaults True when absent:
   `bool(slot["afc_present"]) if "afc_present" in slot else True`); add `_valid_blood_type`
   using `BloodType` (import from `libs.models.enums`), excluding `BloodType.UNKNOWN`; thread
   `blood_type=_valid_blood_type(args.get("blood_type"))` into the `service.record(...)` call.
4. Run → **expect PASS** + `/lint`.
5. **DoD:** УЗИ fields reach `SlotDecision`; a garbage/UNKNOWN blood value → `None`; a valid one
   → passed. Commit: `feat(ф3 lab-enrich): record_analysis schema +УЗИ +blood_type, validate enum`.

**Note.** The two-way capture link `signals.dialog_id` at `mcp_tools.py:212` stays — Task 12's
per-tool drift-lock asserts it. Do not remove.

**Execute micro-divergence (2026-07-13).** T6's `_run_record` passes `blood_type=` into
`service.record(...)`, but `record()` gains that param only in T8 — so T6 alone would leave
`mcp_tools.py` mypy-dirty (call-arg). To keep every commit green, the MINIMAL
`blood_type: str | None = None` param declaration on `record()` is folded into T6 (accept-only,
7 args ≤ cap 8, ARG not in ruff select). T8 adds the actual fire logic using that param. No
behaviour change to T6's scope; T8's scope is unchanged (hook + captured-filled-set).

---

## T7 [P] — Sink port + adapter `blood_type_verified` + `EventType` (changes 7-blood, 8-event)

**Files:** `libs/lab_link/__init__.py`, `apps/potential/adapters/lab_sink.py`,
`apps/potential/models/enums.py`, `tests/apps/potential/adapters/test_lab_sink.py`,
`tests/apps/potential/models/test_enums.py`.
Independent of the lab-enrich tasks (structural addition).

**Produces.**
- `EventType.BLOOD_TYPE_VERIFIED = "blood_type_verified"` (audit trail; read by nobody in the
  fold today — a future AI-verdict corpus consumes it).
- `CandidateLabSink` Protocol gains
  `async def blood_type_verified(self, *, contact_id: int, value: str, file_id: str) -> None: ...`.
- `EventCandidateLabSink.blood_type_verified`: (1) `UPDATE call_bot.contacts SET blood_type=$1
  WHERE id=$2` (contacts is call_bot schema, same pool); (2) append a `blood_type_verified`
  `candidate_event` payload `{value, file_id}`. Idempotent via a SELECT-then-skip keyed on
  `(contact_id, BLOOD_TYPE_VERIFIED, value)` so a poller replay never spams the audit trail.
  `created_by=0` (lab-side, like the other milestones). Logs `lab_sink_blood_written` (INFO).

**TDD steps.**
1. `test_enums.py`: `assert EventType.BLOOD_TYPE_VERIFIED.value == "blood_type_verified"`.
2. `test_lab_sink.py` (real Postgres, existing harness):
   - `test_blood_type_verified_updates_contact_and_writes_event`: seed a contact; call
     `sink.blood_type_verified(contact_id=…, value="II+", file_id="F")`; assert
     `contacts.blood_type == "II+"` and one `blood_type_verified` event with payload
     `{value:"II+", file_id:"F"}`.
   - `test_blood_type_verified_idempotent_same_value`: two calls same value → contact updated,
     exactly ONE event (SELECT-then-skip). A DIFFERENT value → contact re-updated + a new event
     (a genuine re-read is a real fact).
3. Run `pytest tests/apps/potential/adapters/test_lab_sink.py tests/apps/potential/models/test_enums.py -q`
   → **expect FAIL** (member + method absent — probe-proven).
4. Implement: add the enum member; the Protocol method; the adapter method (a small
   `_blood_event_exists(contact_id, value)` SELECT + the UPDATE + `_append`). Keep `libs/lab_link`
   stdlib/typing-only (the Protocol signature adds no import — drift-lock
   `tests/libs/lab_link/…` stays green).
5. Run → **expect PASS** + `/lint`.
6. **DoD:** valid value updates the contact + writes one idempotent audit event; same value
   twice → one event. Commit: `feat(ф3 lab-enrich): sink blood_type_verified port+adapter + EventType`.

**BLAST-GREP.** No DI container change (the sink adapter is already provided; a new METHOD on
an existing Protocol needs no new `@provide`). The port is `Protocol` (structural) → mypy flags
any concrete adapter/test-stub missing the method (§5.5). Grep confirms `CandidateLabSink` has
ONE concrete adapter (`EventCandidateLabSink`) + test stubs; the E2E lab harness sink stub gains
the method (covered in T14's spec-coverage — search `class .*Sink` in `tests/` and add the
no-op method to any stub that fails mypy).

---

## T8 — Blood-group hook fire point in `record()` (change 6, blood half)

**Files:** `apps/lab/services/lab_intake_service.py`,
`tests/apps/lab/services/test_lab_intake_service.py` (or `test_intake_collected_sink.py`).
**Depends:** T6 (`blood_type` arrives), T7 (sink method exists).

**Produces.** `record()` gains a `blood_type: str | None = None` param. AFTER
`apply_to_snapshot` commits and `verdict in _ACCEPT_VERDICTS`, if a slot with
`panel_item == BLOOD_SLOT_ID` was filled THIS call (`slot.filled and slot.file_id ==
inp.file_id`) AND `blood_type is not None` AND `self._sink is not None` AND the send has a
`contact_id` → `await self._sink.blood_type_verified(contact_id=…, value=blood_type,
file_id=inp.file_id)`. Mirror `_report_collected`'s post-commit pattern: narrow infra catch
(`asyncpg.PostgresError`, `asyncpg.InterfaceError`, `ConnectionError`, `TimeoutError`) →
`logger.exception("lab_blood_sink_failed")` + swallow (best-effort); a bug propagates. Log
`lab_blood_type_verified` (INFO, `send_id`+`contact_id`) when fired.

**TDD steps.**
1. Tests (AsyncMock sink):
   - `test_blood_hook_fires_on_blood_slot_fill`: a `record(..., blood_type="III+")` that fills
     `blood_group_rh` this call → `sink.blood_type_verified` called once with the value+file_id.
   - `test_blood_hook_silent_when_no_blood_type`: `blood_type=None` → sink NOT called.
   - `test_blood_hook_silent_when_other_slot`: fills a non-blood slot with `blood_type` set (the
     model shouldn't do that, but code is deterministic) → sink NOT called (the blood slot was
     not filled this call).
   - `test_blood_hook_swallows_infra_error`: sink raises `asyncpg.PostgresError` → `record()`
     still returns the normal verdict dict (best-effort), error logged.
2. Run → **expect FAIL** (param + hook absent).
3. Implement: thread the param from the mutate closure's captured filled-this-call set; add the
   post-commit block after the existing `logger.info("lab_analysis_recorded", …)`.
4. Run → **expect PASS** + `/lint`.
5. **DoD:** blood slot + valid value → one sink call; no value / wrong slot → none; infra error
   swallowed. Commit: `feat(ф3 lab-enrich): blood-group hook — fire sink after ACCEPTED blood fill`.

**Risk.** Blood overwrite races a manager edit (§5.3) — accepted per parent §4.6-8 (lab is the
authority; the `blood_type_verified` event is the audit trail).

---

## T9 — Sink collected payload carries finding entries (change 7, findings)

**Files:** `apps/lab/services/lab_intake_service.py`,
`tests/apps/lab/services/test_intake_collected_sink.py`.
**Depends:** T3 (`finding_entries`).

**Produces.** `_report_collected` appends `finding_entries(snap)` to the `deviations` list
handed to `analyses_collected(...)`. Each numeric entry keeps its shape (the potential parser
defaults `kind="numeric"`); each finding entry carries `kind="finding"` explicitly (§5.2 — the
producer ALWAYS stamps `kind`, so a finding is never silently parsed as a malformed numeric).

**TDD steps.**
1. `test_collected_payload_includes_findings`: snapshot with one out-of-ref numeric parameter
   AND one `has_finding` slot → the `analyses_collected` mock is called with a `deviations` list
   containing BOTH the numeric dict (existing shape) and the finding dict (`kind="finding"`,
   `label`, `finding_text`). `test_collected_payload_clean_panel_no_findings`: clean +
   in-norm → no finding entries.
2. Run → **expect FAIL** (findings not appended).
3. Implement: after the existing numeric list-comp, `deviations.extend(finding_entries(snap))`
   (import `finding_entries` from `apps.lab.models.snapshot`). One list, mixed kinds.
4. Run → **expect PASS** + `/lint`.
5. **DoD:** a collected report with a finding carries a `kind="finding"` entry alongside numeric
   ones. Commit: `feat(ф3 lab-enrich): collected sink payload carries УЗИ finding entries`.

---

## T10 [P] — `Deviation.kind` + parser branch + render branch (change 8)

**Files:** `apps/potential/models/analyses_state.py`,
`apps/potential/services/track_state/compute_analyses.py`,
`apps/potential/features/potential_pipeline/templates/analysis_templates.py`,
`tests/apps/potential/services/track_state/test_compute_analyses_receive.py`,
`tests/apps/potential/features/potential_pipeline/render/test_track_b_analyses_line.py`,
`tests/apps/potential/features/potential_pipeline/templates/` (deviation-line bilingual test).
Independent (potential side; consumes the payload contract fixed in T9 — `kind`/`label`/
`finding_text`).

**Produces.**
- `Deviation` gains `kind: Literal["numeric", "finding"] = "numeric"` (default → old payloads
  read as numeric), `finding_text: str | None = None`, `label: str | None = None`. The existing
  `flag: Literal["above","below"]` becomes `flag: Literal["above","below"] | None = None` (a
  finding has no flag) — verify no consumer assumes non-None flag except `deviation_line`
  (branched below) and `_closed_success_accordion` (already iterates via `deviation_line`).
- `_parse_deviations` branches on `entry.get("kind", "numeric")`: a `"finding"` entry needs only
  `panel_item`+`label`+`finding_text` (skips the numeric `flag`/`value`/`unit` requirement); a
  malformed one is skipped with the existing tolerant `deviation_payload_malformed` warning.
- `ReceiveTemplates.deviation_line(d)` branches: `d.kind == "finding"` →
  `_t(ru=f"⚠️ {d.label}: {d.finding_text}", uz=f"⚠️ {d.label}: {d.finding_text}")` (form-verbatim,
  same string both langs); else the current `• {name}: {value} {unit} (норма …) {arrow}` line.

**TDD steps.**
1. Tests:
   - `test_parse_deviations_finding_entry` (compute_analyses test): feed
     `[{"kind":"finding","panel_item":"us_pelvis_afc","label":"УЗИ малого таза",
     "finding_text":"аденомиоз матки"}]` through an `ANALYSES_COLLECTED` fold → the state's
     `deviations` has one `Deviation(kind="finding", label=…, finding_text=…)` (§5.2: NOT dropped).
   - `test_parse_deviations_numeric_still_works`: an existing numeric entry still parses to
     `kind="numeric"`.
   - `test_parse_deviations_malformed_finding_skipped`: a finding entry missing `label` → skipped
     (tolerant), no crash.
   - `test_deviation_line_finding_render` (templates bilingual test): a finding `Deviation`
     renders `⚠️ УЗИ малого таза: аденомиоз матки` for BOTH `_lang_var` ru and uz.
   - `test_closed_success_accordion_mixes_numeric_and_finding` (`test_track_b_analyses_line.py`):
     a CLOSED_SUCCESS state with one numeric + one finding → the accordion block contains both
     lines.
2. Run the three test files → **expect FAIL** (`kind` field absent — probe-proven).
3. Implement the three edits. In `_parse_deviations`, restructure the per-entry try: read
   `kind = str(entry.get("kind", "numeric"))`; if `finding` → build the finding `Deviation`
   (require `panel_item`/`label`/`finding_text`); else the existing numeric path. Keep the
   tolerant `except (KeyError, TypeError, ValueError)` skip.
4. Run → **expect PASS** + `/lint`.
5. **DoD:** a finding payload renders `⚠️ {label}: {finding_text}` in the SAME accordion block
   under the 🟢 line, bilingual; numeric lines unchanged; malformed finding skipped.
   Commit: `feat(ф3 lab-enrich): Deviation.kind — УЗИ finding line in the manager deviations block`.

**BLAST-GREP.** `flag` widening to `| None`: grep `\.flag` across `apps/potential` render/fold
— only `deviation_line` (branched) and `_parse_deviations` read it. `analyses_seed.py` /
scenario builders that construct `Deviation(...)` positionally must add `kind` or use the
default — grep `Deviation(` in `tests/` and update any positional constructor (the default
keeps them numeric).

---

## T11 [P] — Capture Variant A + single-source close key (carry-ins 1 + 3)

**Files:** `libs/llm/capture/model.py`, `libs/llm/capture/recorder.py`,
`libs/flows/brain_dialog.py`, `libs/llm/engine/claude_runner.py`, and EVERY
`leave_claude_surface` call site:
`apps/lab/features/dialog/handlers.py` (2 sites: on_lab_confirm ~277, on_lab_cancel ~321),
`apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` (2 sites: ~157, ~554),
`apps/potential/flows/text_input_cli.py` (~188),
`apps/qa/services/qa_tab_service.py` (2 sites: ~28, ~39).
Tests: `tests/libs/llm/capture/test_recorder.py`, `tests/libs/llm/capture/test_model.py`, and
the DRY cards `.claude/skills/dry/SKILL.md` (`libs.llm.capture.model` + `.recorder`).

**Produces.**
- `DialogMeta.registry_key -> tuple[str, int, int]` = `(surface.value, key, initiator_id)`
  where `key = dialog_key if dialog_key is not None else initiator_id`. (Two lab operators in
  one topic now get DISTINCT keys — topic shared, initiator differs.) Update the docstring
  (remove the "design defect 1" note; state operator-scoped keying).
- `DialogRecorder._open_by_key: dict[tuple[str, int, int], DialogHandle]` (widen the type).
- `DialogRecorder.close_for(surface, dialog_key, operator_id, outcome)` — pops
  `(surface.value, dialog_key, operator_id)`. Add `DialogRecorder.close_meta(meta, outcome)` —
  pops `meta.registry_key` (the SINGLE-SOURCE close for carry-in 3).
- `brain_dialog._close_capture` → `recorder.close_meta(deps.capture_meta, outcome)` (drops
  `deps.dialog_key` entirely — open-key and close-key can never drift; carry-in 3).
- `claude_runner.leave_claude_surface(tid, managers, *, operator_id, after=None,
  capture_outcome=…)` — NEW required `operator_id`; the close loop calls
  `recorder.close_for(manager.surface, tid, operator_id, capture_outcome)`.
- Every call site passes `operator_id`: lab dialog → `cb.from_user.id` (×2); producer/qa/
  text_input_cli → `tid` (dialog_key == initiator_id == manager tid there — C10).

**TDD steps.**
1. Update `test_model.py`: `registry_key` is now a 3-tuple `(surface, key, initiator)`; add
   `test_registry_key_includes_operator` (two metas same topic, different `initiator_id` →
   different keys). Update `test_recorder.py` sites that compute `meta.registry_key` (already via
   the property — they keep working) and `test_close_for_absent_key_is_noop` to the new
   `close_for(surface, key, operator, outcome)` signature.
2. NEW `test_two_operators_one_topic_distinct_dialogs` (real Postgres, `test_recorder.py`): open
   two handles with the same `dialog_key=send_id` but different `initiator_id` (A, B); assert two
   distinct `brain_dialogs` rows and two distinct registry keys; `close_for(surface, send_id, A,
   CONFIRMED)` closes ONLY A's dialog (B's row still `outcome IS NULL`); then `close_for(...,
   B, ...)` closes B's.
3. NEW `test_close_meta_matches_open_key`: `open(meta)` then `close_meta(meta, ANSWERED)` pops
   the handle (registry empty after).
4. Run `pytest tests/libs/llm/capture/ -q` → **expect FAIL** (2-tuple key, `close_for`/
   `leave_claude_surface` old signature — probe-proven `registry_key today: ('lab_operator', 99)`).
5. Implement model + recorder + brain_dialog + claude_runner + all 7 call sites. Update the two
   DRY cards' registry-key line to `(surface, dialog_key, operator_id)` IN THE SAME COMMIT
   (standing exception 3).
6. Run the capture tests + `pytest tests/apps/lab/features/dialog tests/apps/potential/.../track_b/test_producer_dialog.py tests/apps/qa -q`
   (the call-site consumers) → **expect PASS**. `/lint` all touched files.
7. **DoD:** two operators, one topic → two rows, each closed by its OWN operator's terminal
   action; `_close_capture` uses `capture_meta` only; every `leave_claude_surface` site compiles
   with `operator_id`. Commit: `fix(ф3 capture carry-in 1+3): per-operator registry key (Variant A) + single-source close`.

**Risk (§5.4 High).** Miss a close site → that surface's dialogs leak open. Mitigation: the
NEW required `operator_id` kwarg makes a missed site a TypeError at import/call (mypy) — grep
`leave_claude_surface(` across the repo (7 sites enumerated above) and confirm each passes it;
`close_meta` removes the hand-threaded key at the brain path. The two-operator test proves the
happy path; the mypy signature proves no site is silently skipped.

**BLAST-GREP.** `registry_key` widened → grep `registry_key` in `tests/` (`test_recorder.py`
uses it via the property — unaffected shape-wise, but assertions comparing to a 2-tuple literal
must be updated). `_open_by_key` type annotation change — no runtime break (dict is untyped at
runtime). Automint handles (`register=False`, `DialogMeta` with no `dialog_key`) get
registry_key `(surface, initiator, initiator)` but are never registered → the shape change is
harmless (verified: automint uses `register=False`, `claude_process_manager.py:440`).

---

## T12 [P] — Capture shutdown drain ordering + per-tool drift-lock (carry-ins 2 + 4)

**Files:** `main.py`, `tests/libs/llm/capture/test_dialog_id_drift.py`,
`tests/` (a shutdown-ordering test if feasible — else a source-grep assertion).

**Produces.**
- **Carry-in 2:** in `main.py` lifespan shutdown, `await drain_pending_streams()` (import from
  `libs.llm.engine.claude_runner`) BEFORE `await container.close()` (line ~369) — so in-flight
  fire-and-forget brain-dialog streams finish and enqueue their final capture writes, and THEN
  the provider teardown's `recorder.drain()` (already wired at `libs/providers/dialog_capture.py:23`)
  flushes them before the pool closes. Wrap in its own `try/except` (each shutdown step is
  independent, per main.md).
- **Carry-in 4:** `test_dialog_id_drift.py` asserts EACH write-tool module stamps
  `payload.dialog_id` PER WRITE TOOL (count/enumerate), not mere presence — a future lab write
  tool that omits the stamp fails the lock.

**TDD steps.**
1. Carry-in 4 test rewrite: for each module in `_WRITE_TOOL_MODULES`, parse the write-tool
   `register_tool(...)` blocks (or count `dialog_id=ctx.signals.dialog_id` occurrences vs the
   number of `run=_run_*` write handlers in that module) and assert every write handler passes
   `signals.dialog_id`. Concretely: `mcp_tools.py` has `record_analysis` (write) + `mark_collected`
   (write) — both must stamp; `mcp_producer_tools.py` similarly. Assert the count of
   `signals.dialog_id` occurrences ≥ the count of write-tool `run=` handlers. Add a docstring
   naming the guard. (Keep it a source-grep drift-lock per testing.md §27 — survives refactors.)
2. Carry-in 2: add `test_shutdown_drains_pending_streams` if the lifespan is testable via the
   e2e harness; otherwise a source-grep assertion in a small test that `main.py` calls
   `drain_pending_streams` textually BEFORE `container.close` (assert the index of the former
   substring < the latter). Prefer the source-grep (deterministic, no lifespan boot).
3. Run `pytest tests/libs/llm/capture/test_dialog_id_drift.py -q` → **expect FAIL** (presence-only
   today; the per-tool count assertion is new).
4. Implement: the `main.py` one-line reorder (drain before close); the drift-lock rewrite.
5. Run → **expect PASS** + `/lint`.
6. **DoD:** `main.py` drains streams before closing the container; the drift-lock counts stamps
   per write tool. Commit: `fix(ф3 capture carry-in 2+4): drain streams before container close + per-tool dialog_id drift-lock`.

**Execute divergence (2026-07-13, carry-in 2).** `main.py::lifespan` ALREADY trips C901 +
PLR0912 + PLR0915 on HEAD (a long linear boot/shutdown orchestration); the project's
git-diff-scoped `/lint` never re-flagged an unchanged file, and these are LATENT (no test
enforces them — the only size gate is the noqa-count ratchet `test_noqa_counts_do_not_grow`,
which counts noqas, not violations). A `# noqa` would therefore BREAK the ratchet. Resolution:
add the drain as a BARE `await drain_pending_streams()` (it is exception-safe by construction —
`gather(return_exceptions=True)` — so it needs no wrapper), which is complexity-NEUTRAL (0 new
branches, 0 new decision points). main.py's lint state is thus identical to HEAD (3 pre-existing
latent errors, unchanged), no noqa added, ratchet stays green. Also: T5's `apply_slotting` PLR0912
noqa was REVERTED and the per-decision loop extracted into `_fill_decisions(...)` (drops branches
≤12) so no noqa is added there either. Flag to owner: a later lifespan split would clear the
pre-existing debt.

**Risk.** Low — carry-in 2 is ordering only (the store is Postgres/durable; D7 re-attaches on
the next `open()`). If the drain hangs (a stuck stream), the existing `try/except` logs
`shutdown_error` and shutdown proceeds (main.md: each step independent).

---

## T13 — lab-operator brain rules (change 9, `dev-ai-brain`)

**Files:** `ai/surfaces/lab-operator/CLAUDE.md` (via the `dev-ai-brain` skill — INVOKE it
first; eval-guarded, additive rules only, no existing rule rewritten).
**Depends:** T5, T6 (the tool fields the rules instruct the model to use must exist).

**Rules to add (design §4.7, drafted — finalize via `dev-ai-brain`):**
- **УЗИ reading.** When `read_file` returns an ultrasound conclusion: pass the «Заключение:»
  text verbatim as `conclusion`, «Рекомендовано:» as `recommendation`, and set
  `has_finding=true` when the conclusion NAMES a pathology (аденомиоз, диффузные изменения,
  мастопатия…), `false` for «эхопатология не выявлена». You relay the sonographer's words; you
  do not diagnose.
- **Donor pelvic follicle count.** For a donor girl's pelvic УЗИ (`us_pelvis_afc`): set
  `afc_present=true` ONLY when the form gives the antral-follicle count; if missing,
  `afc_present=false` — the code will not close the slot and asks the lab to have the
  sonographer add the count. Put the count into `parameters` (right/left).
- **Blood group.** For «группа крови + резус»: pass `blood_type` in canonical form
  (`I+`,`I-`,`II+`,`II-`,`III+`,`III-`,`IV+`,`IV-`) ONLY when read clearly; if unclear, OMIT
  `blood_type` (do not guess).
- **Анкета.** The paper questionnaire photographed at регистратура: slot each page with
  `panel_item="anketa"`, `is_form=true`, no parameters. Several pages are one slot — send them
  all; each is accepted.

**Steps.**
1. Invoke `dev-ai-brain`; follow its structure/eval-trigger process. Add the four rule blocks
   additively (no rewrite of the existing «Working a result form» / «The panel» sections; place
   the УЗИ/blood rules under «Working a result form», the анкета rule under «What arrived → what
   to do»).
2. Run the brain drift-locks (`grep -r "brain" tests/apps/lab` — the fix-4 brain drift-locks
   assert literal contracts like `OUTPUT-LANGUAGE:`/Latin-script; do not break them). Confirm
   the Latin-script and OUTPUT-LANGUAGE literals remain intact.
3. `/lint` N/A (markdown). **DoD:** the brain instructs the model on `conclusion`/`has_finding`/
   `afc_present`/`blood_type`/анкета; existing literal contracts intact.
   Commit: `feat(ф3 lab-enrich): lab-operator brain — УЗИ reading, donor AFC, blood_type, анкета`.

**Note.** This is a BEHAVIOUR-of-the-model change, but the CODE gates (seatbelt, blood enum
validation) do NOT trust it — determinism stays in code (T5/T6). The brain only supplies
judgment.

---

## T14 — Knowledge-sync: lab system spec + manager skill (change 12)

**Files (each via its named skill):**
- `docs/system/apps/lab/intake.md` — via `dev-system-spec`: document the УЗИ slot storage
  (`conclusion`/`recommendation`/`has_finding`), the donor AFC seatbelt (`MISSING_FOLLICLE_COUNT`),
  анкета multi-page acceptance, the panel changes (fluoro removed, анкета added, donor pelvic =
  AFC variant), the blood-group hook (`blood_type_verified` event + `contacts.blood_type`
  overwrite), and the manager-card `⚠️ УЗИ` finding line. Update
  `docs/system/apps/lab/logging-events.md` with `lab_blood_type_verified`/`lab_sink_blood_written`.
- `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md` — via `dev-manager-skill`: the
  manager now sees УЗИ findings in the deviations block, a verified blood group auto-fills the
  card, and a donor бланк without the follicle count is asked to be completed. Bilingual RU/UZ,
  UZ verbatim from code.

**Steps.**
1. Invoke `dev-system-spec`; sync `intake.md` + `logging-events.md` to the shipped code
   (T1–T10). Invoke `dev-manager-skill`; sync the `lab-intake` manager skill.
2. Also sweep test sink stubs: grep `class .*Sink` / `blood_type_verified` in `tests/` — any
   `CandidateLabSink` test double missing the new method fails mypy → add a no-op (from T7 BLAST-
   GREP).
3. `pytest tests/` FULL → **expect PASS** (the done-gate). `/lint` clean on all changed `.py`.
4. **DoD:** the spec + manager skill describe УЗИ storage, panels, blood hook, and the card
   finding line; full suite green; lint clean. Commit:
   `docs(ф3 lab-enrich): sync lab system spec + manager skill (УЗИ storage, panels, blood hook)`.

---

## Spec-coverage map (requirement → task; no orphans)

| Design requirement | Task(s) |
|---|---|
| §4.1 Slot +conclusion/recommendation/has_finding (change 1) | T2 |
| §4.2 SlotDecision fields + apply_slotting store + AFC seatbelt + анкета multi-page (change 2) | T5 |
| §4.3 record_analysis schema +УЗИ +blood_type validate (change 3) | T6 |
| §4.4 finding_entries view (change 6-lab) | T3 |
| §4.4 collected payload carries findings (change 7-findings) | T9 |
| §4.4 Deviation.kind + parser + render Variant A (change 8) | T10 |
| §4.5 blood hook fire point (change 6-blood) | T8 |
| §4.5 sink blood_type_verified port+adapter (change 7-blood) | T7 |
| §4.5 EventType.BLOOD_TYPE_VERIFIED (change 8-event) | T7 |
| §4.6 panels: fluoro drop, анкета, AFC donor pelvic, PanelItem +label_ru/+is_document (change 4) | T1 |
| §4.7 lab-operator brain (change 9) | T13 |
| §4.8 capture carry-in 1 Variant A (change 10) | T11 |
| §4.9 carry-in 3 single close-key source | T11 |
| §4.9 carry-in 2 shutdown drain | T12 |
| §4.9 carry-in 4 per-tool drift-lock | T12 |
| §5.1 slot-id constants + drift-lock (High risk) | T1 |
| §4.4 change 5: FileVerdict.MISSING_FOLLICLE_COUNT + reply line | T4 |
| doc sync: system spec + manager skill (change 12) | T14 |

No orphan requirement; no orphan task. §5.2 (kind default masks producer bug) tested in T9
(producer always stamps `kind`) + T10 (finding entry renders, not dropped). §5.5 (adapter
forgets method) tested by mypy Protocol conformance (T7) + test-stub sweep (T14).

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design change (§3 rows 1–12 + §5.1) maps to a task in the
  coverage map; terminology (`finding_entries`, `AFC_SLOT_ID`, `blood_type_verified`, Variant A)
  matches the design + existing code (`registry_key`, `_report_collected`, `_STATUS_LINES`).
- [x] COMPLETENESS: PASS — coverage map has no orphans; every branch tested (seatbelt True/False/
  after-foreign-gate; finding vs numeric vs malformed; blood fires/silent/infra-error; two
  operators one topic). Clarify log C1–C10 closed.
- [x] GRANULARITY: PASS — 14 tasks, each one file-cluster + its tests, independently reviewer-
  rejectable; no mega-step; no placeholder (`TBD`/`etc.` absent).
- [x] DEPENDENCY: PASS — topological order valid (T1/T2/T4 foundational → T3/T5/T6 → T8/T9 →
  T13 → T14; T7/T10/T11/T12 marked `[P]` and truly independent — different apps/modules). No
  two-deploy migration (no migration at all).
- [x] TESTABILITY: PASS — each task states the test name(s), the `pytest <path> -q` run cmd, the
  expected FAIL cause, and the DoD with concrete example values (`us_pelvis_afc`, `"аденомиоз
  матки"`, `"II+"`, the two-operator distinct-rows assertion).
- [x] FRESH-EXECUTOR: PASS — every file path is exact; the SURROGATE_DONOR comprehension, the
  blood-hook fire condition, and the 7 close-site `operator_id` values are spelled out.
- [x] SAFETY: PASS — additive-only, no migration, no persisted-state change; rollback = revert the
  touched module (JSONB defaults absorb old data). Irreversible actions: none (not deployed).
- [x] RELOCATIONS: N/A — no file is moved or renamed (all changes edit modules in place;
  verified reuse verdict = extend, no new module).
- [x] OBSERVABILITY: PASS — new stable INFO events `lab_blood_type_verified` (hook fired) +
  `lab_sink_blood_written` (adapter wrote); the seatbelt reject rides the existing
  `lab_analysis_recorded` verdict; findings ride the existing `analyses_collected` fold. A dev
  can reconstruct a blood verification and a finding from the logs + the audit event.
- [x] ERROR-SURFACING: PASS — the blood hook's infra catch is `logger.exception`
  (`lab_blood_sink_failed`) → `TelegramErrorHandler` → error topic (best-effort swallow, mirrors
  `_report_collected`); a bug propagates to middleware. No silent failure; the lab UI is never
  broken by a sink error (the collected/blood reports are best-effort by design).
- [x] GROUND-TRUTH: PASS — all facts probed at Plan time via `uv run python`: `Slot` lacks
  conclusion/has_finding; `Deviation` fields = 6 (no kind); `PanelItem` fields = id/display/kind
  (no label_ru); panel counts 33/36/11; `SURROGATE_DONOR` pelvic = `['us_pelvis']`; DON+SUR_DON
  carry fluorography; `FileVerdict` lacks MISSING_FOLLICLE_COUNT; `EventType` lacks
  BLOOD_TYPE_VERIFIED; `BloodType` = I+..IV-/UNKNOWN="Не знаю"; `registry_key` = 2-tuple
  `('lab_operator', 99)`. Internal-fact citations inline (`mcp_tools.py:157/212`,
  `lab_intake_service.py:293`, `handlers/dialog/handlers.py:176`, `analyses_state.py:14`).
  External-API ledger: N/A (no new external dep).
- [x] CROSS-REFS: PASS — task refs (T1–T14) and design §refs verified against their targets after
  final numbering; the coverage map lists all 14 tasks + every §4/§5 item; clarify-log C1–C10 are
  referenced only where resolved.
- [x] RED-FIXTURES: PASS — every "failing test" is proven red by a Plan-time probe (fields/members/
  counts/key-shape don't exist yet). New-symbol cases (`finding_entries`, `close_meta`) are
  trivially red (ImportError/AttributeError). No already-green "failing" fixture.
- [x] PATH-PIN: PASS — every cited source/test path verified to EXIST (listed via `ls`/`find` in
  the session): `panels.py`, `snapshot.py`, `slotting.py`, `mcp_tools.py`, `enums.py`,
  `templates.py`, `lab_intake_service.py`, `lab_link/__init__.py`, `lab_sink.py`,
  `analyses_state.py`, `compute_analyses.py`, `analysis_templates.py`, `track_b_analyses_line.py`,
  `model.py`, `recorder.py`, `brain_dialog.py`, `claude_runner.py`, `main.py`, the 7 close sites,
  the test files, `ai/surfaces/lab-operator/CLAUDE.md`, `docs/system/apps/lab/intake.md`,
  `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md`. NEW files marked «created by T1/T?»
  (the drift-lock test, per-tool drift rewrite).
- [x] BLAST-GREP: PASS — no DI container graph change (new Protocol METHOD on an existing sink,
  no new `@provide`); migration count `applied == 37` UNCHANGED (no migration — a task adding a
  migration is flagged WRONG); panel-count assertions enumerated (T1: `test_render.py:33/34`,
  `test_lab_board_e2e.py:224`); `Deviation(` positional constructors in `tests/` swept (T10);
  `registry_key`/`leave_claude_surface(` call sites enumerated (T11 — 7 sites + 2 DRY cards);
  test sink stubs missing `blood_type_verified` swept via mypy (T7/T14). No ban-/scope-list
  addition conflicts (the new drift-lock `_SCOPE`-style tuples list exactly the programs the
  panels carry).
- [x] REUSE-CATALOG: PASS — §3 catalog check done: nearest components are all EXISTING and
  EXTENDED (`libs.llm.capture.model`/`recorder` — registry key is a documented extension point;
  `apps.lab.features.board.panels`/`card_ops`; the deviation path). No new module. Cites the
  design's `reuse_probe` report (`## New components/concepts`: 0 duplicate families in-area;
  repo total 34). The `model`+`recorder` DRY cards are updated in T11's commit (standing
  exception 3). No re-run needed — the plan introduces no component/concept the design's probe
  did not cover.
