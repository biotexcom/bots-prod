# conveyor-2-lab-enrich (ф3) — design

Phase-specific design that refines the parent §4.23-A map row **ф3** into an
implementable spec. Parent spec of record: `2026-07-09-conveyor-2-doctor-design.md`
(§4.6-6/7/8, §4.11 `blood_type_verified`) — SURVIVES until ф9. This doc refines the
slice only; it never redesigns a §4.x section.

**Owner sign-off carried into this doc (2026-07-13):** forks №1→Variant A, №2→confidence
gate, №4→additive-only were approved verbatim; the whole conveyor-2 is far from prod, so
#4 needs no mid-collection machinery (additive JSONB defaults cover stale snapshots for
free). Capture carry-ins 2/3/4 collapse into one implementation task to hold Plan ≤16.

## 1. Problem

**Context.** ф1 built the lab intake/slotting spine: per-program panels of `Slot`s
(`apps/lab/features/board/panels.py`), a deterministic code rulebook
(`apps/lab/services/slotting.py::apply_slotting`), the `record_analysis` operator tool,
and a reverse sink (`libs/lab_link` → `apps/potential/adapters/lab_sink.py`) that reports
the `analyses_collected` milestone (numeric deviations) onto the girl's manager card.
ф3 enriches the LAB SIDE so the collected set is doctor-ready and the manager sees УЗИ
findings: store the ultrasound sonographer's verdict text, fix the program panels, and
verify the blood group from the lab form. Delivery composition to the doctor (albums,
video re-upload, packs) is ф4/ф7 — NOT here. ф3 is storage + panels + the manager-card
⚠️ line + the blood hook. Owner also folded four ф2 capture-store residuals into this
phase (they touch only `brain_dialogs`, never the live lab UI).

**Decision drivers.**
- *Determinism* — every accept/reject/close decision stays in CODE; the model only
  supplies judgment (unchanged ф1 split). New УЗИ/blood fields must not move a gate into
  the model.
- *Additive & reversible* — new `Slot` fields ride `lab_sends.snapshot jsonb`; old
  snapshots parse via Pydantic defaults (database.md §20). No migration, no backfill.
- *Monorepo boundaries* — `apps/potential` must NOT import `apps/lab`; every lab→manager
  fact crosses via the reverse `CandidateLabSink` port payload only.
- *One truth, one render loop* — УЗИ findings join the EXISTING ⚠️ deviations block
  (parent §4.6-6), not a parallel list.
- *No silent medical loss* — a УЗИ бланк without its required content (donor follicle
  count) must NOT silently close a slot.

**Success criteria.**
1. A УЗИ бланк's «Заключение/Рекомендовано» text + a has-finding judgment persist on the
   slot; a finding surfaces on the manager card as `⚠️ УЗИ малого таза: аденомиоз матки`.
2. Panels: fluorography gone; «Анкета» slot present in all programs; the donor pelvic УЗИ
   is the antral-follicle variant; a donor pelvic бланк with no follicle count does not
   close its slot.
3. A confidently-read «группа крови + резус» updates `contacts.blood_type` and writes a
   `blood_type_verified` audit event.
4. The four ф2 capture residuals are fixed (per-operator registry key; shutdown drain;
   single close-key source; per-tool drift-lock).
5. `pytest tests/` green; `/lint` clean; Plan ≤16 tasks.

**Out of scope.** Doctor-side delivery/packs/video (ф4/ф7); vision reading of анкета
fields (pages travel as images); the doctor groups/topics; any parent §4.x redesign.

## 2. Decision

Reuse verdict: **extend** `apps.lab.services.slotting` + `apps.lab.models.snapshot` +
`libs.lab_link` + `libs.llm.capture.model` + `libs.llm.capture.recorder` — no new module, no
migration. The probe
(`## New components/concepts`) found 0 duplicate families in-area; every touch-point is an
existing catalog component: `apps.lab.services.slotting` (Slot rulebook), `panels.py`,
the manager deviation path (`Deviation` + `deviation_line` + `compute_analyses`), the
reverse port `libs.lab_link` + `EventCandidateLabSink`, and the capture cards
`libs.llm.capture.model` / `recorder`. Net-new artifacts: additive `Slot`/`PanelItem`/
`SlotDecision`/`Deviation` fields, one `record_analysis` schema extension, one
`EventType.BLOOD_TYPE_VERIFIED` member, one sink port method, lab-operator brain rules.
No new files, no DB migration (JSONB-additive + existing columns/tables).

**Resolved forks (owner-approved).**
- **№1 — УЗИ finding carrier → Variant A.** `Deviation` gains a discriminated `kind`
  (`"numeric"` default | `"finding"`) + a `finding_text`/`label` pair. `deviation_line`
  branches: a finding renders `⚠️ {label}: {finding_text}` inside the SAME ⚠️ block. One
  list, one render loop (parent §4.6-6). Rejected Variant B (a parallel `us_findings`
  list threaded through snapshot→sink→state→render) — more surface, two code paths for one
  concept, contradicts «join the existing block».
- **№2 — blood hook confidence gate.** `contacts.blood_type` is overwritten ONLY when the
  operator supplies an explicit `blood_type` value that maps to a real `BloodType` member
  (UNKNOWN/garbage excluded) — the operator omits the field when unsure (judgment), CODE
  validates the enum (determinism). No free-text parsing.
- **№4 — panels additive-only.** New panels apply to new sends; in-flight snapshots are
  untouched (Pydantic defaults). No compat machinery (owner: not on prod).

This is a single-dominant-criterion call per fork (no 3-option matrix needed): determinism
+ additivity + boundary-safety point at one approach each.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | `Slot` +`conclusion` +`recommendation` +`has_finding` (JSONB-additive) | `apps/lab/models/snapshot.py` |
| 2 | `SlotDecision` +`conclusion` +`recommendation` +`has_finding` +`afc_present`; `apply_slotting` stores them + donor-pelvic AFC seatbelt + анкета multi-page accept | `apps/lab/services/slotting.py` |
| 3 | `record_analysis` schema +УЗИ fields +`blood_type`; parse/validate | `apps/lab/mcp_tools.py` |
| 4 | Panels: drop `fluorography`; add `anketa` to all programs; `_SURROGATE_DONOR` pelvic → AFC variant; `PanelItem` +`label_ru` +`is_document` | `apps/lab/features/board/panels.py` |
| 5 | `FileVerdict.MISSING_FOLLICLE_COUNT`; per-file reply text | `apps/lab/models/enums.py`, `apps/lab/features/board/templates.py` |
| 6 | `finding_entries(snap)` derived view; blood-hook fire point after ACCEPTED blood fill | `apps/lab/models/snapshot.py`, `apps/lab/services/lab_intake_service.py` |
| 7 | Sink port +`blood_type_verified(...)`; `analyses_collected` payload carries finding entries | `libs/lab_link/__init__.py`, `apps/potential/adapters/lab_sink.py` |
| 8 | `EventType.BLOOD_TYPE_VERIFIED`; `Deviation` +`kind`/`finding_text`/`label`; `_parse_deviations` branch; `deviation_line` branch | `apps/potential/models/enums.py`, `apps/potential/models/analyses_state.py`, `apps/potential/services/track_state/compute_analyses.py`, `apps/potential/features/potential_pipeline/templates/analysis_templates.py` |
| 9 | lab-operator brain: УЗИ reading (conclusion/recommendation/has_finding), donor AFC rule + seatbelt reply, `blood_type`, анкета pages | `ai/surfaces/lab-operator/CLAUDE.md` (`dev-ai-brain`) |
| 10 | Capture carry-in 1 (Variant A): `DialogMeta.registry_key`+operator; `close_for` + every call site | `libs/llm/capture/model.py`, `libs/llm/capture/recorder.py`, `libs/flows/brain_dialog.py`, `libs/llm/engine/claude_runner.py` |
| 11 | Capture carry-ins 2+3+4 (one task): shutdown `drain_pending_streams()`; `_close_capture` key from `capture_meta`; per-tool `dialog_id` drift-lock | `main.py`, `libs/flows/brain_dialog.py`, `tests/libs/llm/capture/test_dialog_id_drift.py` |
| 12 | Doc sync: lab system-spec (УЗИ storage + panels) + manager skill (manager sees УЗИ findings) | `docs/system/apps/lab/*`, `ai/surfaces/qa-assistant/*` |

## 4. Detail

### 4.1. Slot УЗИ storage (change 1)
`Slot` gains three optional fields, defaulted so old JSONB parses unchanged:
```python
conclusion: str | None = None       # the «Заключение:» text verbatim (None for a bare video)
recommendation: str | None = None   # the «Рекомендовано:» text when present
has_finding: bool = False           # reader's judgment: names a pathology vs «не выявлено»
```
`has_finding` is the deterministic switch every downstream render reads (parent §4.6-6:
«recorded once; every render decision is then deterministic on it»). Numeric protocol
values (эндометрий, АФК справа/слева, день цикла, тиреоидный объём + printed norm) keep
flowing into the EXISTING `parameters` list — they already join the deviation machinery via
`snapshot.deviations()` when flagged. No shape change there.

### 4.2. Slotting rulebook (change 2)
`SlotDecision` gains `conclusion`/`recommendation`/`has_finding`/`afc_present` (last defaults
`True` so non-pelvic slots are unaffected). `apply_slotting` writes the УЗИ fields onto the
filled slot alongside `analysis_name`/`parameters` (same `slot.model_copy(update=…)` site).

**Donor-pelvic AFC seatbelt (parent §4.6-7).** A NEW gate, deterministic, code-only: when a
decision targets `us_pelvis_afc` and `afc_present is False`, `apply_slotting` returns
`FileVerdict.MISSING_FOLLICLE_COUNT` (the slot does NOT close) and the per-file reply asks
«попросите узиста дописать подсчёт антральных фолликулов». The flag is explicit (not
string-matched against parameter names — that would be a stringly-typed trap); the brain
sets it only when the count is on the form. Placed AFTER the existing judgment gates (name/
form/panel/freshness) so a foreign or stale file still rejects first; it fires only on a
would-be-valid pelvic donor fill.

**Анкета multi-page (parent §4.6-7).** The `anketa` slot is a DOCUMENT slot (no parameters,
no `form_date` freshness, `is_document=True` on the PanelItem). It closes on the first
captured page; additional pages of the SAME anketa must be ACCEPTED, not rejected as
`DUPLICATE`. Rule: a fill targeting an already-filled `is_document` slot with a DIFFERENT
`file_id` is accepted and appended to the trail (not date-deduped) — the `_is_newer`
date-replace branch is skipped for document slots. No vision field-reading (pages travel as
images); the slot just needs ≥1 page to be «собрано».

### 4.3. record_analysis schema (change 3)
Additive optional properties on `_RECORD_SCHEMA`: `conclusion`, `recommendation`,
`has_finding` (bool), `afc_present` (bool), and top-level `blood_type` (string). `_run_record`
threads them into `SlottingInput`/`SlotDecision`. `blood_type` is validated in the tool
layer against `BloodType` (unknown/garbage → dropped to None, like the `_parameter` flag
re-validation) so a model typo can never persist a bad enum. Schema `required` unchanged
(all new fields optional) — a blood-test document that answers none of them slots exactly as
today.

### 4.4. Manager-card ⚠️ УЗИ line (changes 6, 7, 8) — Variant A
**Derived view.** `snapshot.py` gains `finding_entries(snap) -> list[dict]`: for every filled
slot with `has_finding is True`, emit `{"kind": "finding", "panel_item": slot.panel_item,
"label": <PanelItem.label_ru>, "finding_text": slot.conclusion or ""}`. The RU label is read
from `panels.py` on the LAB side (lab-domain) and travels in the sink payload — `potential`
never imports `panels.py` (boundary-safe).

**Sink payload.** `_report_collected` appends `finding_entries(snap)` to the existing
`deviations` list handed to `analyses_collected` (each numeric entry keeps its shape; the code
adds `"kind": "numeric"` implicitly via the parser default). One list, mixed kinds.

**Parser + render (potential).** `Deviation` gains:
```python
kind: Literal["numeric", "finding"] = "numeric"   # default → old payloads read as numeric
finding_text: str | None = None
label: str | None = None                          # RU region label for a finding
```
`_parse_deviations` branches on `kind`: a `"finding"` entry needs only `panel_item`+`label`+
`finding_text` (skips the numeric `flag`/`value`/`unit` requirement); a malformed one is
skipped with the existing tolerant warning. `deviation_line` branches: `kind=="finding"` →
`_t(ru=f"⚠️ {label}: {finding_text}", uz=…same…)` (form-verbatim text, one string both langs,
mirroring the existing numeric line); else the current `• {name}: {value} {unit} …` line. The
УЗИ finding thus lands in the SAME accordion block under the 🟢 analyses line
(`_closed_success_accordion`). Clean slots (`has_finding False`) emit nothing.

### 4.5. Blood-group hook (changes 6, 7, 8)
**Fire point.** In `record()`, AFTER `apply_to_snapshot` commits and `verdict == ACCEPTED`,
if the `blood_group_rh` slot was filled THIS call and the operator supplied a valid
`blood_type`, call `self._sink.blood_type_verified(contact_id=…, value=…, file_id=…)`. This
mirrors `_report_collected`'s post-commit sink pattern: infra errors
(`asyncpg`/`Connection`/`Timeout`) are logged + swallowed (best-effort, like the collected
report); a bug propagates. The pure `apply_slotting` stays I/O-free — the hook lives in the
service, not the rulebook.

**Sink method.** `CandidateLabSink` (reverse port, `libs/lab_link`) gains:
```python
async def blood_type_verified(self, *, contact_id: int, value: str, file_id: str) -> None: ...
```
`EventCandidateLabSink` implements it: (1) `UPDATE call_bot.contacts SET blood_type=$1 WHERE
id=$2` (same pool — contacts is call_bot schema); (2) append a `blood_type_verified`
`candidate_event` with payload `{value, file_id}` (parent §4.11). Idempotent via the existing
SELECT-then-skip pattern keyed on `(contact_id, blood_type_verified, value)` so a poller
replay never spams the audit trail. The card reads `contacts.blood_type` (already rendered at
`formatting.py:294` `🏥 {_blood_type_display(...)}`) — the event is audit-only.

**Event.** `EventType.BLOOD_TYPE_VERIFIED = "blood_type_verified"` (potential enums). Read by
nobody in the fold today (audit trail); a future AI-verdict corpus consumes it.

### 4.6. Panels (change 4)
`PanelItem` gains `label_ru: str` (RU medical term for manager-facing composition) and
`is_document: bool = False`. Panel edits:
- `_DONOR` and `_SURROGATE_DONOR`: remove the `fluorography` item entirely.
- All three programs: append `_doc("anketa", display="Anketa", label_ru="Анкета")`.
- `_SURROGATE_DONOR`: the pelvic УЗИ item becomes the AFC variant (`us_pelvis_afc`,
  «Kichik tos UZI + antral follikulalar soni»), matching `_DONOR`.
- `label_ru` filled for every item (UZ display stays for the lab group; RU rides the payload).
`panel_block`/`force_uz` rendering unchanged (still uses `display`).

### 4.7. lab-operator brain (change 9, `dev-ai-brain`)
Additive rules (drafted here; placed at Execute via `dev-ai-brain`, eval-guarded). No
existing rule is rewritten.
- **УЗИ reading.** When `read_file` returns an ultrasound conclusion: pass the «Заключение:»
  text verbatim as `conclusion`, «Рекомендовано:» as `recommendation`, and set
  `has_finding=true` when the conclusion NAMES a pathology (аденомиоз, диффузные изменения,
  мастопатия…), `false` for «эхопатология не выявлена / без эхопатологии». You do not
  diagnose — you relay the sonographer's words and mark whether a finding is named.
- **Donor pelvic follicle count.** For a donor girl's pelvic УЗИ (`us_pelvis_afc`): set
  `afc_present=true` ONLY when the form gives the antral-follicle count; if it is missing, set
  `afc_present=false` — the code will not close the slot and the lab is asked to have the
  sonographer add the count. Put the follicle count into `parameters` (right/left).
- **Blood group.** For «группа крови + резус»: pass `blood_type` in canonical form
  (`I+`,`I-`,`II+`,`II-`,`III+`,`III-`,`IV+`,`IV-`) ONLY when you read it clearly. If it is
  unclear or unreadable, OMIT `blood_type` (do not guess) — the code leaves the card's group
  untouched.
- **Анкета.** The paper questionnaire photographed at регистратура: slot each page with
  `panel_item="anketa"`, `is_form=true`, no parameters. Several pages are one slot — send them
  all; each is accepted.

### 4.8. Capture carry-in 1 — Variant A (change 10)
`DialogMeta.registry_key` becomes `tuple[str, int, int]` = `(surface.value, key, operator_id)`
where `operator_id = self.initiator_id` (the operator tid). Two lab operators in one topic now
get distinct keys (topic shared, initiator differs), so operator A's ✅ can only ever close A's
own dialog. `DialogRecorder.close_for(surface, dialog_key, outcome)` →
`close_for(surface, dialog_key, operator_id, outcome)`; the `_open_by_key` pop key becomes the
full triple. **CRITICAL reconciliation (hand-off warning):** every close site must pass the
operator id AND the same `dialog_key` the open used, or the pop misses and the dialog leaks
open. Sites (grepped): `claude_runner.py:244` (`recorder.close_for(manager.surface, tid, …)` —
today passes `tid` as the key; must pass the open's `dialog_key` + operator id), `brain_dialog.py:184`
(`_close_capture` — see carry-in 3), and `leave_claude_surface` callers (qa, producer_dialog,
lab dialog handlers, text_input_cli) which forward into `close_for`. Plan tasks each site with a
grep-count. Test: two operators, one topic, interleaved opens → two distinct `brain_dialogs`
rows, each closed by its OWN operator's terminal action.

### 4.9. Capture carry-ins 2+3+4 — one task (change 11)
- **2 (lost tail on restart).** `main.py` lifespan shutdown calls `await drain_pending_streams()`
  BEFORE `container.close()` (line ~332/369) so in-flight fire-and-forget capture streams land
  before the pool closes. One line; the store is Postgres (durable), this is ordering only.
- **3 (single close-key source).** `_close_capture` derives the close key from
  `deps.capture_meta` (the same object `open()` registered under), not `deps.dialog_key` — so
  open-key and close-key can never drift (and it stays correct under Variant A's triple key).
- **4 (per-tool drift-lock).** `test_dialog_id_drift` asserts each write-tool module stamps
  `payload.dialog_id` per write tool (count/enumerate), not mere presence — a future lab write
  tool that omits the stamp fails the lock.

### 4.10. No migration
`Slot`/`PanelItem`/`SlotDecision`/`Deviation` changes are additive dataclass/Pydantic fields;
snapshots live in `lab_sends.snapshot jsonb`, events in `candidate_events.payload jsonb`;
`contacts.blood_type` and `candidate_events` already exist. Old JSONB parses via defaults
(database.md §20). Zero `db/migrations/**` files.

## 5. Grill results (pre-mortem design-grill)

1. **Stringly-typed slot ids (`us_pelvis_afc`, `anketa`, `blood_group_rh`) — High.** The
   seatbelt, the document-slot branch, and the blood hook all key on exact slot-id strings.
   *Future edit:* someone renames a panel id or adds a program whose pelvic slot has a new id →
   the seatbelt silently never fires; a donor бланк with no follicle count closes the slot.
   *Mitigation:* centralize the special ids as module constants in `panels.py`
   (`AFC_SLOT_ID`, `ANKETA_SLOT_ID`, `BLOOD_SLOT_ID`) referenced by both panels and slotting;
   a drift-lock test asserts each program that should carry the AFC/anketa slot actually does.
2. **`Deviation.kind` default masks a producer bug — Medium.** `kind` defaults `"numeric"` for
   read-compat, so a finding entry missing its `kind` is silently parsed as a (malformed)
   numeric and dropped. *Mitigation:* the lab producer ALWAYS stamps `kind` explicitly; a unit
   test feeds a finding entry through `_parse_deviations` and asserts it renders (not dropped).
3. **Blood overwrite races the manager — Medium.** The hook overwrites `contacts.blood_type`
   unconditionally on a confident read; if a manager edits the group at the same moment, last
   writer wins. *Accepted:* parent §4.6-8 says the lab-verified value REPLACES the stated one —
   the lab is the authority. Logged (`blood_type_verified` event = audit trail) so the change is
   traceable.
4. **Capture close-key drift after Variant A — High.** Adding `operator_id` to the key touches
   ~5 close sites; miss one and that surface's dialogs leak open (never `abandoned`, never
   `confirmed`). *Mitigation:* carry-in 3 (single source from `capture_meta`) removes the
   hand-threaded key at the brain path; the two-operator test + a `leave_claude_surface`
   signature that REQUIRES the dialog_key make a missed site a type/test failure, not silent.
5. **Sink method added to the port but one adapter forgets it — Medium.** `CandidateLabSink` is
   a `Protocol`; a test double or a second adapter that doesn't implement `blood_type_verified`
   fails only where called. *Mitigation:* the port is `Protocol` (structural) — mypy flags a
   non-conforming concrete adapter; the E2E lab harness's sink stub gets the method.
6. **Анкета «accept every page» reopens the duplicate-scare bug — Medium.** Skipping the
   date-dedup for document slots means a genuinely re-sent identical page is accepted, not
   flagged 🔁. *Accepted:* an anketa page has no form_date and pages legitimately repeat; the
   J2 idempotency (same file_id re-run) still no-ops, so only DIFFERENT file_ids append —
   acceptable for a multi-page paper pack.

Red-team / inversion: what guarantees failure? Moving the AFC/blood decision INTO the model
(non-deterministic), or letting `potential` import `panels.py` for the RU label (boundary
break). The design does neither — the seatbelt/blood gates are code, the RU label rides the
payload.

## 6. Self-review
Reviewed for: duplication (none — all extends; one render loop for numeric+finding); bottlenecks
(none — same locked-transaction path; hook is one post-commit sink call); ambiguity (slot-id
constants resolve the stringly-typed risk); contradictions (boundary rule honored — no
cross-project import); scope (12 changes, Plan collapses capture 2/3/4 → target ≤16 tasks);
edge cases (bare video → no conclusion; missing endometrium; unclear blood → omit; anketa
multi-page). Unproven assumption promoted to §5.1 (slot-id constants). Passed.

## 7. Out of scope
Doctor-side delivery/packs/video re-upload (ф4/ф7); doctor groups/topics/verdict (ф4/ф5);
vision reading of anketa fields; any parent §4.x redesign; deployment (big-bang, owner-gated).

## New components/concepts

reuse_probe `"ultrasound conclusion recommendation has_finding slot fields; УЗИ finding
manager card deviation line; blood_type_verified event blood group hook; panel fluorography
removal anketa slot antral follicle count; per-operator dialog capture registry key"`
`--area apps/lab --area apps/potential --area libs/llm/capture`:
- **similar symbols:** `BloodType` (`libs/models/enums.py:72`) — extended-as-target (validate
  against it); `FileCategory` (`libs/models/enums.py:55`) — enum-add pattern precedent; no
  symbol to reuse-as-is beyond the ones already located by hand.
- **similar features:** the two logging-event registries (add `blood_type_verified` /
  finding-render events, never rename); `Enum Display Values` (`_blood_type_display`) — the
  card already renders the group, the hook only feeds it.
- **duplicate families in area:** 0 (repo total 34) — nothing to extract; every touch is an
  additive extension of an existing component.

Reuse verdict: **extend** — `apps.lab.services.slotting`, `apps.lab.models.snapshot`,
`apps.lab.features.board.panels`, the manager deviation path
(`apps/potential/.../analysis_templates.py` + `compute_analyses` + `analyses_state`), the
reverse port `libs.lab_link` + `EventCandidateLabSink`, and the capture cards
`libs.llm.capture.model` / `libs.llm.capture.recorder`. One new `EventType` member; no new
module; no migration.
