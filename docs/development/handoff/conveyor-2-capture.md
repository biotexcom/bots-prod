# Hand-off — conveyor-2-capture (ф2)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф2 conveyor-2-capture".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — **§4.20 is this
phase's whole spec**; §4.23-A row ф2 is its budget + goal. (The design is MULTI-PHASE: it lives
until ф9's Post-work. Do not delete it.)
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
**Every brain conversation of every surface is recorded from day one** — one append-only store,
written by ONE seam (the brain ENGINE), so a future surface is captured automatically and per-flow
work is zero. Two tables (§4.20): `brain_dialogs` (one conversation: surface · party · contact_id ·
initiator · `flow_run_id` · `conversation_id` · outcome · a `context` JSONB) + `brain_dialog_turns`
(its replies, written AS THEY HAPPEN so a dialog that dies mid-way keeps everything already said:
`actor` · `kind` · a `payload` JSONB). Design principles: a COLUMN only where SQL filters or joins,
everything else JSONB (no migrations for new keys) · NO db enums (a new surface/outcome/kind is a
new text value) · append-only, retention forever · big tool results by REFERENCE (file №, size),
never by copy. Two-way link: every event a brain writes anywhere (`candidate_events`, lab/doctor
case events) carries `dialog_id` as an additive JSONB key, so a verdict on a card is one hop from
the conversation that produced it — and back.
Budget per the map: **~7–9 tasks**. `context.expected` (the ОЖИДАЕТСЯ cheat-sheet, §4.22-1) stays
EMPTY here — it is filled in ф6.

## LOCKED decisions (from the design — do not re-litigate)
- ф2 and ф3 (`lab-enrich`) are mutually INDEPENDENT; their order may swap on the owner's word.
  Both depend only on ф1, which is DONE.
- ONE writer seam — the engine — not per-flow capture calls. That is the whole point of the phase.
- No `FOREIGN KEY` on `contact_id`: the conversation archive outlives the contact (the trash must
  not touch history).
- `brain_dialogs` lives in the `call_bot` schema (the monorepo's single Postgres), migrations under
  `db/migrations/`.

## SCOPE of next step
**Design** (`dev-design`) — read §4.20 in full, then scope the slice: the exact engine seam (where
in `libs/llm/engine/` a turn is observable for EVERY surface — `ClaudeProcessManager.send` is the
one funnel all four managers already share), the write path (fire-and-forget, must never block a
trainee/manager reply — `CLAUDE.md`: no UI wait > 500ms), what a `kind`/`outcome` vocabulary starts
with, and how `dialog_id` reaches the events other flows write. Produce the design doc + create this
hand-off's Design tick.

## READ-FIRST
1. Design **§4.20** (the spec of record) + the §4.23-A map row ф2 (goal, deps, budget).
2. **§4.23-H — «ф1 Post-work — what the quality gate found»** (NEW, 2026-07-13): six items are
   still OPEN and several touch the same brains ф2 will read. Item 1 (the normalizer brain claims
   «you have none here» about tools, which is false on `MANAGER_ANALYSES`) is the one most likely
   to surprise you.
3. `libs/llm/engine/claude_process_manager.py` — `_read_brain` (prompt assembly) and the `send`
   path; `libs/llm/engine/normalizer_surface.py` (the `SurfaceConfig` registry: every surface is
   one row, and that is where a capture hook sees them all).
4. `.claude/rules/database.md` §18–20 (the `candidate_events` precedent: append-only + JSONB
   payload evolution) and §15–19 (migrations).
5. `tests/libs/llm/engine/test_brain_corpus_integrity.py` — the ф1 Post-work locks. If you add a
   surface or a common fragment, these are the tests that will speak to you.

## GOTCHAS (carried from ф1 — they cost real time)
- **The dev bot must be RESTARTED to load a brain edit** (brains are read at APP-scope manager
  construction). A bot found running at session start may be days old.
- **Video can only be ingested on the LOCAL Bot API stand** (`LabIntakeService._download` treats a
  video as an absolute on-disk path written by that server — which is what PROD runs). On the cloud
  stand every video intake dies on `FileNotFoundError` and retries 5×. Not a bug.
- **A fabricated callback cannot reach a handler** that lacks `@flags.callback_answer(pre=False)`:
  `CallbackAnswerMiddleware(pre=True)` answers against real Telegram BEFORE the handler and a
  made-up callback id always 400s. Drive ✍️ flows by writing the FSM `waiting_input` state directly.
- **A parallel owner session commits to `master` in the same checkout.** Every commit here used
  `git commit -- <paths>` (explicit pathspec). Keep doing that.
- Fixture traps: `period_started` is a ReasonCode, NOT an EventType · `contact_passports.doc_type`
  is a closed Literal (`booklet`/`id_card`/`international`) and anything else fails loud ·  HISTORY
  renders only the CURRENT cycle, so an event backdated before `added_to_pipeline` is invisible to
  the brain while STATE still shows its effect.

## NOT DONE / residual (mandatory)
- Nothing of ф2 is started — this is a SEED. No stage is ticked.
- The six §4.23-H items are OPEN and were deliberately NOT fixed at ф1's Post-work: each is a
  brain-BEHAVIOUR edit, and the design guards behaviour with the eval belt, not with review. They
  need the owner's word (and, for the brain edits, a belt run). They are NOT ф2's job unless the
  owner says so.
- Probe 7 (a named weekday resolves to the wrong date) stays RED — by decision it is fixed in **ф6**
  as code-composed calendar dates (design §4.22-1a); ф1's probe 7 is its regression test.
- `click` 8.3.1 carries CVE-2026-7246 (command injection in `click.edit()`, fixed in 8.3.3). It is
  transitive (uvicorn / deepeval), our code never imports click, `click.edit()` is never called →
  UNREACHABLE. Not bumped: dependencies were untouched by this phase and a lock change rides its own
  verification. Owner's call.
- process-observations: 2 rows appended at ф1's Post-work; **3 of the 4 ф1 rows are now APPLIED
  (owner chat go 2026-07-13, same session):** the `dev-ai-brain` «code-emitted literals intact»
  gate item · `dev-post-work` reviews the PHASE's commit range, never `main..HEAD` · METHOD.md
  gained the deterministic-oracle law. Still open (`⏳`): the asymmetric brain-filename drift-lock —
  deferred deliberately; scope MEASURED 2026-07-13 (not the earlier «~6 sites» guess): full ф1
  house-style fix (no `*.md` name in any assembled prompt) = ~40 sites in 12 files (RED 11/27/27
  per surface); minimal fix (only names whose content is absent from that prompt, or nonexistent)
  = 11 sites in 5 normalizer rule files (LAB is already clean: RED 0). Owner picks the variant;
  either way it rides the §4.23-H belt run.

## ⚠️ Owner — proposals (from ф1's Post-work; each: what · re-run · harden)
- **The brain says it has no tools, and it does.** `ai/surfaces/potential-normalizer/CLAUDE.md`
  §Knowledge boundaries · re-run: assemble the prompt (`_read_brain` on the normalizer brain +
  its 5 common fragments) and grep it for both «you have none here» and «Call `search_identity`» —
  both are in the same 46k-char string · harden: state the truth («you have no filesystem and no
  browsing; the tools you may call are the ones your surface's rules name») and re-run the belt.
  Same file: the declared output set («exactly one of three things») omits the CONFIRM that the
  producer flow requires.
- **QA-assistant writes Uzbek with no script rule.** `apps/qa/providers/qa_provider.py` builds its
  manager directly, bypassing `SurfaceConfig` → `common=()` · re-run:
  `grep -rniE "latin|cyrillic" ai/surfaces/qa-assistant/CLAUDE.md` → nothing · harden: route QA
  through a `build_qa_config` (which also makes the `normalizer_surface.py` docstring true) or pass
  `uzbek-latin.md` into its ctor. It changes QA's prompt, hence its token draw — owner's call.
- **A 13th duplicate family the §4.23-B map missed:** ❓/⚠️/💬 are fully defined in BOTH
  `conductor.md` step 3 and `dialog-output.md` §The question markers · re-run: read the two
  sections side by side · harden: one home (the markers file), the other keeps the METHOD only.
- **`4-actions.md` routes three ACTIONs to `treatment.md` §1/§2/§3** — no such file, no such
  sections · re-run: `grep -n "treatment.md" ai/surfaces/potential-normalizer/.claude/rules/*.md` ·
  harden: cite the section TITLE, per the sweep's own house style.
- **The brain-filename drift-lock is asymmetric** (process-observations row, ⏳ — the ONE ф1 row
  still open): `test_normalizer_brain_assembles_from_ai_tree` pins `"1-formatting" not in assembled`
  (and assembles with `common=()`). Scope MEASURED 2026-07-13 — two variants, owner picks:
  **A (full, the ф1-locked «cite section titles» style):** rewrite ~40 citation sites in 12 files;
  lock = no `*.md` name in ANY assembled prompt (zero-maintenance, subsumes the 1-formatting pin);
  RED today: LAB 11 · ANALYSES 27 · TREATMENT 27 occurrences. **B (minimal, fix only the LIES):**
  11 sites in 5 normalizer rule files — `treatment.md §1/§2/§3` + `reason-quality.md` (files don't
  exist; the ACTION routing table points at nothing), `purchase-control.md` (loaded nowhere),
  `refusal-tone.md` (absent on TREATMENT); lock = per-surface «no name whose content is absent /
  nonexistent»; LAB already clean (RED 0). §4.23-H item 3 is a subset of either variant. Both are
  brain-text edits → the §4.23-H belt run, first in the pack.
- **List-threshold contradiction in the normalizer brain** (§4.23-H item 7, added 2026-07-13):
  `CLAUDE.md` §Style «3+ items» vs `1-formatting.md` §2 «2+» · re-run: read the two lines side by
  side · harden: one threshold, one home — rides the §4.23-H belt run.
- **`purchase-control.md` reaches no model** (0 include sites, deliberate until Конвейер-3) while
  `7-treatment.md` §Money points AT it in a prompt that ships today · re-run:
  `grep -rn "purchase-control" apps/ libs/ --include="*.py"` → nothing · harden: wire it when the
  treatment money flow goes live, or drop the pointer until then.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/2026-07-13-conveyor-2-capture-design.md`
(or fold into the existing design if the owner prefers §4.20 as-is; the map says ф2 has its own
Design stage). Tick Design here with its work-commit hash, then hand off to Plan.

## OUT of scope
- ANY doctor-conduit behaviour — tables, groups, dispatch, verdicts, messaging (ф4–ф9).
- The lab-enrich slice (ф3) — independent phase, do not merge it in.
- `context.expected` / the ОЖИДАЕТСЯ cheat-sheet — ф6.
- The §4.23-H open items — owner's decision, not ф2's mandate.
