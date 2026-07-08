# conveyor-1-fix-2b — design (engine & anti-fraud, round 2)

> Seed: `docs/development/plans/2026-07-07-conveyor-1-fix-2-design.md` §4.7–4.9 + §4.9а
> (owner decisions 2026-07-07, committed `43401b42`). Foundation:
> `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
> Owner lifted the "after fix-2a deploy" precondition on 2026-07-08 — the phase starts now.
> Overview + both design forks approved by the owner in-session 2026-07-08 («согласен»).

## 1. Problem

Fix-2a shipped the dialog/UX half of the fix-2 seed. This phase ships the ENGINE half:
three owner-approved decisions (model tier, vision routing, an anti-fraud file guard) plus
the deploy-2 sanitation migration that fix-2a's code cleanup (`1c3a6229`) prepared.

**Context facts (read from code this session):**
- A working-tree TEMP edit (`normalizer_surface.py:131`, `MODEL_SONNET`, uncommitted) is the
  owner's live test of decision 1 — it makes exactly 4 tests red
  (`test_normalizer_surface.py::test_build_normalizer_config_shape_manager`,
  `test_normalizer_provider.py::test_both_providers_wire_opus`,
  `test_normalizer_brain.py::test_treatment_normalizer_provider_injects_brain_and_deny_list`,
  `test_normalizer_brain.py::test_normalizer_provider_injects_brain_and_deny_list`;
  pytest run 2026-07-08: `4 failed, 15 passed`). This design ABSORBS the edit; the file
  itself is NOT touched until Execute (owner instruction).
- Vision routing today is uniform: `DocumentReaderService(primary=Gemini, fallback=Claude)`
  for every read (`libs/providers/vision.py:80`); the fallback fires ONLY on `unreadable` —
  a wrong-but-parseable read never falls back (`document_reader.py:206`). At live acceptance
  Gemini missed a clearly-legible passport MRZ (contact 27) and nothing corrected it.
- The `FileClassifier` category label is written fire-and-forget AFTER capture
  (`capture.py:202`) and is best-effort — at first-read time a fresh file is almost always
  still `UNCLASSIFIED`, so a label-only route would race.
- Lab intake captures files with `contact_id=None` (`lab_intake_service.py:455`) — the
  `files.contact_id` column cannot anchor a cross-girl check for lab files; the authoritative
  "accepted for girl X" record is `lab_events(analysis_slotted)` → `lab_sends.contact_id`.
- `lab_partners.board_topic_id` is `NOT NULL` (mig `call_bot/019`), `general_topic_id`
  nullable (mig `call_bot/020`); code stopped reading both in `1c3a6229` (deploy 1 of
  database.md §19). Test seeds still INSERT them (6 sites). Highest applied call_bot
  migration = `021` → this phase ships `022`.

**Decision drivers**
- Read quality where it is load-bearing (passport MRZ) — the acceptance bug must be
  structurally impossible, not "usually fine".
- Cost: bulk reads (analyses forms, УЗИ video) off the $200/mo Claude pool, onto Vertex.
- Determinism: routing and the anti-fraud verdict are CODE decisions (foundation §1
  AI/code split) — never a model judgment, never a racy label.
- No false accusations: the duplicate guard must not reject a legitimate file.
- Migration hygiene: database.md §18/§19 (new-file-only; deploy 2 only after deploy 1).

**Success criteria**
- The 4 red tests are replaced by green Sonnet pins; lab-operator + Claude-vision configs
  pin Sonnet too; QA config still pins Opus.
- A passport photo in the producer dialog is read by Claude first — deterministically,
  label present or not; a video is read by Gemini always.
- A byte-identical file already slotted for a DIFFERENT girl is rejected with its own
  verdict, trail entry, `lab_events` row naming the other girl, and a topic reply the
  operator can act on. A file merely CAPTURED (not slotted) for another girl passes.
- `lab_partners` topic columns are gone; migrations + full suite green; seeds updated.

**Out of scope** — see §7.

## 2. Decision — approach + forks

All four items are owner decisions from the seed; the design work was mapping them onto the
existing machinery and closing two forks. No web research agents were launched: the external
facts are proven by the owner's live TEMP test (Sonnet alias serving the producer dialog
since 2026-07-07) and by production code (Gemini reads `gs://` video natively —
`gemini_reader.py`); everything else was full-file local reading.

**Fork 1 — vision routing key (owner approved the recommendation).** Options considered:
(a) pure per-`files.category` routing — REJECTED: the label is async + best-effort, so a
fresh passport would race to the default route, and a Gemini read that is wrong-but-parseable
never triggers the fallback (the exact acceptance failure); (b) surface+mime only — safe but
ignores a label when we DO have one; (c) **CHOSEN — deterministic base + label refinement**:
`mime video/* → Gemini` always; else `category` when already known (`PASSPORT → Claude`,
form-like → Gemini); else by surface (`MANAGER_ANALYSES → Claude` primary — passports arrive
there; everything else → Gemini primary). The other reader is always the fallback. The
owner's rule «паспорт → Claude, анализы+видео → Gemini» holds deterministically; the one
deviation (a fresh unlabeled analysis photo attached by the manager reads on Claude) is rare
and quality-safe, only marginally pool-costed.

**Fork 2 — "already belongs to another girl" authority (owner approved the
recommendation).** Options: (a) `files.contact_id` by hash (the seed's literal
`contact_by_hash`) — REJECTED: a file once wrongly attached AND REJECTED under girl X would
forever poison the hash and reject its true owner later (false accusation); (b) **CHOSEN —
slotted-only authority**: hash → sibling `files` rows → their `telegram_file_id`s →
`lab_events(event_type='analysis_slotted', payload->>'file_id')` → `lab_sends.contact_id ≠`
current. Fires only on a file genuinely ACCEPTED for another girl; (c) JSONB scan of
`lab_sends.snapshot` slots — rejected (unindexed, couples to snapshot shape). Companion
hygiene fix: lab intake starts capturing with `contact_id=send.contact_id` (total-capture
doctrine, foundation §10).

## 3. Changes — overview (numbered; approved by owner 2026-07-08)

| № | What changes | Where |
|---|---|---|
| 1 | Model → Sonnet 5 on the Claude REASONING surfaces: `build_normalizer_config` (legalizes the TEMP edit), `build_lab_operator_config`, `build_document_reader_config` — all via the named `MODEL_SONNET` constant (two are bare `"opus"` literals today). QA untouched (Opus, owner 2026-06-16). 4 red tests flipped to Sonnet pins + 2 more `"opus"` pins flipped (`test_normalizer_surface.py:45,62`) | `libs/llm/engine/normalizer_surface.py` · `tests/libs/llm/engine/test_normalizer_surface.py` · `tests/apps/potential/providers/test_normalizer_brain.py` · `tests/apps/potential/providers/test_normalizer_provider.py` |
| 2 | Per-category vision routing (fork 1): reader order computed per read; escalation/degradation pages generalized for a dynamic (primary, fallback) order | `libs/llm/engine/document_reader.py` · `libs/providers/vision.py` (+ routing unit tests) |
| 3 | Cross-contact duplicate-file guard (fork 2): `FileVerdict.REJECTED_DUPLICATE_FOREIGN`, first gate in `apply_slotting`, additive `FileTrail` fields, `lab_events` payload naming the other girl, topic reply with her name, `LabRepository` lookup + expression index (mig `lab/007`), capture attribution fix | `apps/lab/services/slotting.py` · `apps/lab/services/lab_intake_service.py` · `apps/lab/repositories/lab_repo.py` · `apps/lab/models/{enums,snapshot}.py` · `apps/lab/features/board/{templates,intake_render}.py` · `db/migrations/lab/007_*.sql` |
| 4 | Sanitation migration `call_bot/022_drop_lab_partners_topic_columns.sql` (deploy 2 after `1c3a6229`) + 6 seed/INSERT sites updated | `db/migrations/call_bot/022_*.sql` · 5 test files + `others/acceptance/seed_lab.py` |

Each item carries its OWN acceptance (backlog row mandate) — listed per change in §4.

## 4. Detail

### 4.1 Model → Sonnet 5 (reasoning surfaces)

`libs/llm/engine/normalizer_surface.py`:
- `build_normalizer_config` (`MANAGER_ANALYSES` + `TREATMENT`): `model=MODEL_SONNET` with a
  comment citing the owner decision 2026-07-07 + the per-surface escape hatch (revert ONE
  builder to `MODEL_OPUS` if acceptance shows a quality drop). The TEMP comment is replaced.
- `build_lab_operator_config`: `model="opus"` literal (line 106) → `model=MODEL_SONNET`.
- `build_document_reader_config`: `model="opus"` literal (line 84) → `model=MODEL_SONNET`
  (this is the Claude VISION path — the seed pins "Claude/Sonnet frontier vision" for
  passports, so the vision manager itself moves to Sonnet).
- Constants over literals everywhere the model is set (the greppability rule already stated
  at the old `MODEL_OPUS` site); docstrings that say "Opus" at these three builders updated.
- `SurfaceConfig.model` default (`"sonnet"` literal, line 37) → `MODEL_SONNET` for the same
  greppability (no behaviour change).
- NOT touched: `apps/qa/providers/qa_provider.py` (`MODEL_OPUS`, owner decision 2026-06-16,
  pinned by `test_qa_provider_model.py`); `ClaudeProcessManager` default; the
  `test_claude_process_manager.py` explicit-arg passthrough test.

Tests (replaces the 4 red with correct pins):
- `test_normalizer_surface.py:104` → `cfg.model == MODEL_SONNET`; lines 45, 62 (`"opus"`
  pins for document-reader + lab-operator configs) → `MODEL_SONNET`.
- `test_normalizer_brain.py:63,86` → `mgr._model == MODEL_SONNET` (comments updated — the
  "silent downgrade" guard now guards the SONNET lock).
- `test_normalizer_provider.py`: builder-source grep (line 43) → `"model=MODEL_SONNET"`;
  the surrounding comment (line 38) updated.

Working-tree protocol: the TEMP edit stays uncommitted and untouched until Execute; Execute
rewrites the line (same value, proper comment) and commits it WITH the flipped tests in one
commit, so no intermediate state is red.

Acceptance (own): 4 previously-red tests green + full suite green; live producer dialog +
one lab intake on LAB confirm Sonnet quality (owner has been running the producer half since
2026-07-07); `claude`-CLI Usage shows the surfaces on Sonnet.

### 4.2 Per-category vision routing

**Routing rule (pure function, precedence top-down):**
1. `ref.mime.startswith("video/")` → (Gemini, Claude) — only Gemini reads video natively;
   the Claude fallback keeps the ffmpeg montage path.
2. `record.category is FileCategory.PASSPORT` → (Claude, Gemini) — a KNOWN passport label
   (hash-dedup re-send or a landed classify) routes to Claude on ANY surface.
3. `record.category in {ANALYSIS_FORM, CONCLUSION, ULTRASOUND_VIDEO, SCREENSHOT, RECEIPT}`
   → (Gemini, Claude) — known form-like labels stay on cheap bulk vision even when attached
   on the manager surface.
4. Else (`UNCLASSIFIED`/`OTHER` — the race window, or no label): by surface —
   `Surface.MANAGER_ANALYSES` → (Claude, Gemini); every other surface (`LAB_OPERATOR`,
   `DOCTOR_OPERATOR`, default) → (Gemini, Claude).

**Placement.** The rule is a small pure function in `libs/vision/` (unit-testable precedence
table); `DocumentReaderService` applies it. The service's ctor changes from positional-role
(`primary`/`fallback`) to named adapters (`gemini=`, `claude=`); `read()` resolves the order
per file from `(record.mime, record.category, surface)` — all three already available at the
existing `files`-row resolution (`document_reader.py:182-197`). `libs/providers/vision.py`
updates the construction only (both adapters already built there). No schema change, no new
DI seam.

**Escalation/degradation generalization.** Today's branches hardcode "Gemini primary /
Claude fallback" in both logic and page text (`document_reader.py:215-251`). Rework:
- the degradation page (case 1) names the ACTUAL failed primary and serving fallback;
- the both-unreadable branch (cases 2+3) keeps its provider-keyed axis: prefer the
  `VisionErrorSource.CLAUDE` axis when the Claude-SIDE cause is in `_CLAUDE_CAUSES`
  (credit/auth are "serious → immediately" regardless of which position Claude held),
  else page on the primary's cause. `VisionErrorSource`/`InfraErrorCause` enums unchanged.
- `document_read_started` log gains `route=` (chosen primary + which precedence rule fired)
  so any read is reconstructable from logs (logging.md §4).

**Deliberately unchanged:** `llm_usage` stays Gemini-only accounted (owner 2026-07-03;
`StreamEvent` carries no token counts) — Claude-primary passport reads are pool-billed and
unmetered; the cost-tracking phase may revisit. The wrong-but-parseable risk on the GEMINI
side (analyses) also stays — that is today's accepted behaviour for bulk forms.

Tests: unit precedence table for the route function (each rule + tie-breaks); service tests
for both orders (fallback fires each direction; degradation page names the right provider;
double-page invariant re-pinned for BOTH orders); a regression test: fresh UNCLASSIFIED
photo + `MANAGER_ANALYSES` → Claude first; video + `MANAGER_ANALYSES` → Gemini first.

Acceptance (own): on LAB — a passport photo through the producer dialog logs
`route=claude/…` and links identity (MRZ present); an analysis form + a УЗИ video through
the lab topic log `route=gemini/…`; kill Gemini creds → passport still reads (fallback
Gemini→Claude unaffected), analyses degrade to Claude with ONE degradation page.

### 4.3 Cross-contact duplicate-file guard (anti-fraud)

**Verdict.** New `FileVerdict.REJECTED_DUPLICATE_FOREIGN = "rejected_duplicate_foreign"`
(StrEnum member; the total `_STATUS_LINES` dispatch + its coverage test force the bilingual
status line — hard-UZ on screen, e.g. «⛔ Файл другой девушки» / «⛔ Boshqa qizning fayli»,
final wording at Execute).

**Gate (pure).** `SlottingInput` gains `duplicate_of: ForeignDuplicate | None = None` where
`ForeignDuplicate` is a frozen slotted dataclass `{contact_id: int, display_name: str}`.
`apply_slotting` rejects with the new verdict as the FIRST gate — before `unreadable`: the
signal is byte-deterministic and independent of operator judgment, so no later gate may
shadow it.

**Trail + event (same atomic mechanism as every verdict).** `FileTrail` gains additive
optional fields `duplicate_of_contact_id: int | None = None`,
`duplicate_of_name: str | None = None` (JSONB-additive, database.md §20) so the poller
repaint path re-renders the warning idempotently. The `analysis_rejected` `lab_events`
payload carries `duplicate_of_contact_id` for this verdict — written in the SAME transaction
by the existing `record()` mutate.

**Lookup (I/O in the service, code authority stays pure).** In
`LabIntakeService.record()`, before the locked mutate and only when `send.contact_id` is not
None (a pre-1c send skips the guard with a WARNING log):
1. current file's `content_hash` from its `files` row (`by_telegram_file_id(inp.file_id)`;
   row missing → skip guard + WARNING — capture runs before the operator, so this signals a
   capture bug, never blocks intake);
2. one `LabRepository` method `foreign_slotted_contact(content_hash, exclude_contact_id)
   -> ForeignDuplicate | None`: sibling `files` rows by hash (`idx_files_hash`) → their
   `telegram_file_id`s → `lab_events` rows `event_type='analysis_slotted' AND
   payload->>'file_id' = ANY(...)` → join `lab_sends` (`contact_id <> $exclude`) → join
   `contacts` for the display name; newest hit wins. The join lives in `LabRepository`
   (lab-domain tables; plain SQL joins into `call_bot.contacts` are fine — no cross-project
   import). The seed's `libs/files/repo.py::contact_by_hash` is superseded by fork 2's
   slotted-only authority (decision-reversal noted here; the seed is WIP and stands
   corrected by this doc).
3. hit → `dataclasses.replace(inp, duplicate_of=...)`.

**Index.** `db/migrations/lab/007_events_slotted_file_id_index.sql`: partial expression
index on `call_bot.lab_events ((payload->>'file_id')) WHERE event_type = 'analysis_slotted'`
(database.md §1 — the lookup's WHERE column).

**Reply.** The topic reply names the other girl: `file_reply` renders the status line plus
«…: <display_name>» when the trail carries `duplicate_of_name` (both call sites — live edit
and poller repaint — go through `file_reply`, so one change covers both). Board card
unchanged; file-level problems stay INSIDE the topic (seed §4.10 rule).

**Attribution fix.** `intake_file` captures with `contact_id=send.contact_id` (send already
fetched in the flow) instead of `None` — total-capture doctrine; also makes future
files-level queries meaningful. Historical `None` rows are dev-only (prod has no lab rows).

**Logging.** Guard hit → `lab_duplicate_foreign_detected` at INFO (send_id, contact_id,
duplicate_of_contact_id, file_id) + the existing `lab_analysis_recorded` with the new
verdict. No error-topic page (a business signal, not infra — F4 precedent).

Behaviour notes (owner-visible):
- Same girl re-sends her own file (any `telegram_file_id`, same bytes) → guard passes
  (contact match) → normal gates (J2 idempotent / `DUPLICATE` by date) — unchanged.
- The guard fires only on files ACCEPTED for another girl; a wrongly-attached-and-rejected
  file never poisons its true owner (fork 2 rationale).
- A duplicated CONTACT (same person under two contact ids) would flag her own re-send as
  foreign — the reply names the "other girl", so the operator/manager sees instantly it is
  the same person and resolves by hand. Accepted (rare, curated pipeline).

Tests: pure gate (first-gate precedence incl. vs `unreadable`; no-op when `duplicate_of` is
None), repo lookup against real PG (slotted hit · captured-but-rejected miss · same-contact
miss · no-contact skip), service wiring (`record()` injects the flag; event payload carries
the id), render (reply names the girl; UZ branch), plus the `_STATUS_LINES` coverage test
auto-enforcing the new line.

Acceptance (own): on LAB — drop girl A's accepted form into girl B's topic (fresh
`telegram_file_id`, same bytes) → ⛔ reply naming A, trail + `analysis_rejected` event with
`duplicate_of_contact_id`, B's panel unchanged; drop the same form back into A's NEW send →
accepted/`DUPLICATE` (no foreign flag).

### 4.4 Sanitation migration — DROP the retired lab_partners columns

`db/migrations/call_bot/022_drop_lab_partners_topic_columns.sql`:

```sql
ALTER TABLE call_bot.lab_partners
    DROP COLUMN IF EXISTS board_topic_id,
    DROP COLUMN IF EXISTS general_topic_id;
```

Deploy 2 of database.md §19 — deploy 1 (code stops reading: `LabConfig`, `LabPartner`,
`active()` SELECT, `set_general_topic_id` deleted) shipped in `1c3a6229`. New file only
(§18); number 022 (021 is taken by the undeployed `021_drop_lab_partners_panel.sql`;
Обзвон-2's future migration takes the next free number after this).

Reference-site sweep (grep 2026-07-08, prod code has ZERO column reads left):
- INSERT/seed sites to update in the SAME change: `tests/apps/lab/scenarios/conftest.py`,
  `tests/apps/lab/scenarios/test_lab_sweep_job.py`,
  `tests/apps/lab/repositories/test_lab_partners_repo.py`,
  `tests/apps/potential/services/test_identity_search.py`,
  `tests/apps/potential/scenarios/test_producer_dialog_e2e.py`,
  `others/acceptance/seed_lab.py`.
- NOT touched (name-only, no column access): `topic_group_guard.py` `board_topic_id`
  constructor param (semantic: the General thread id — callers pass `GENERAL_THREAD_ID`),
  its test, and the RETIRED-comment lines in `config.py`/`lab_partners_repo.py`.

Acceptance (own): `run_migrations` applies 022 on the dev DB; `others/acceptance/seed_lab.py`
runs green against the migrated DB; full suite green (the per-worker template rebuilds with
022 applied).

## 5. Grill results (pre-mortem + red-team + inversion)

Failure-imagination ("3 months later this failed — why?"), each with disposition:
1. **Sonnet quality regression on a NON-producer surface** (lab-operator slotting judgment /
   treatment): the producer dialog is live-proven, the other two are not. MITIGATE: per-item
   acceptance (§4.1) exercises lab intake on Sonnet before the phase closes; per-surface
   escape hatch is a one-line revert per builder.
2. **Dynamic-order escalation double-pages or names the wrong provider** (the current logic
   + its test pins assume Gemini-primary). MITIGATE: §4.2 reworks the branch provider-keyed
   and re-pins the double-page invariant for BOTH orders.
3. **Guard false-positive on a duplicated CONTACT** (same girl, two ids — her own file flags
   foreign). ACCEPT: reply names the "other" girl so a human resolves it at a glance; rare
   in the curated pipeline. Noted in §4.3 behaviour notes.
4. **Guard misses recompressed fraud** (re-photographed/re-saved file → new bytes, new
   hash). ACCEPT explicitly: this is a byte-hash guard, not perceptual hashing; a future
   phase may add pHash if the owner sees real cases.
5. **Burst race around the guard**: two byte-identical files for two girls processed
   concurrently — neither is slotted yet, both pass. ACCEPT: the fraud premise requires a
   PRIOR accepted file; the window is seconds and the per-send FIFO already serializes
   within a send. A post-hoc sweep is a possible follow-up, not built now (YAGNI).
6. **Classifier mislabels a passport as `screenshot`** → rule 3 routes it to Gemini →
   MRZ risk returns for that file. MITIGATE: precedence puts `PASSPORT` label ABOVE
   form-like labels, and the unlabeled/OTHER case falls to the surface rule (Claude on the
   manager surface, where passports arrive); a mislabeled passport on the manager surface is
   the residual risk — bounded by the classifier's `SCREENSHOT`-vs-`PASSPORT` confusion rate
   on identity documents, judged acceptable (fallback still exists for unreadable reads).
7. **Seed/INSERT misses after the DROP** → a test or `seed_lab.py` crashes on a dropped
   column. MITIGATE: §4.4 enumerates every INSERT site (grep-verified); the per-worker test
   template applies 022, so ANY missed site fails loudly in the suite, not in prod.

Red-team: "what breaks under concurrency/bad input/partial failure?" — the guard lookup runs
OUTSIDE the row-locked transaction (read-only, race noted in 5.5); a missing files row skips
the guard loudly rather than blocking intake; Gemini-down passports still read (Claude
primary), analyses degrade with one page (§4.2 acceptance drills exactly this).
Inversion — what would guarantee failure: routing by a model-supplied hint (brain lies),
routing by the async label alone, keying the guard on `files.contact_id` (false
accusations), dropping columns while code still reads them. The design does none of these.
Prerequisite feasibility: no owner-side or external setup — Vertex, CLI auth, migrations
runner all live; nothing to grant or provision.

## 6. Self-review

Passed 2026-07-08 (author, main context): duplication — none added (routing is ONE pure
function; guard reuses the existing verdict/trail/event mechanism); bottlenecks — the
per-read route adds zero I/O (record already fetched); the guard adds one indexed lookup per
`record()`; ambiguity — forks written out with rejected options; contradictions — seed's
`contact_by_hash` supersession is stated in §4.3 (decision-reversal sweep: the seed doc is
WIP-marked and stands; backlog row rewritten at finish); scope — 4 medium items, one phase,
no split needed; conventions — StrEnum member, frozen dataclasses, additive JSONB, `_t`
bilingual line, structured events, migrations per database.md, DI unchanged.
Knowledge-sync (draft @Design): specs to sync at Execute —
`docs/system/libs/vision/vision-capture.md` (routing rule + escalation change),
`docs/system/apps/lab` intake spec + `docs/system/libs/intake.md` (new verdict + guard),
`docs/system/libs/lab-partners.md` (columns gone). No manager-skill or brain changes (the
guard and routing are code-side; brains untouched).

## 7. Out of scope

- QA assistant model (stays Opus — owner 2026-06-16).
- Manager-card surfacing of the fraud signal (`candidate_events` marker / advisor line) —
  the lab topic warning + `lab_events` row are this phase's surface; fix-3's advisor work
  is the natural home for card-side display.
- Passport cross-girl reuse guard (fix-3 item 4 owns passport resolution).
- Perceptual-hash (recompression-proof) matching — byte-hash only (grill 5.4).
- Gemini removal — explicitly NOT happening; both readers stay.
- Обзвон-2 migration numbering conflict — noted in backlog, not this phase's file.
