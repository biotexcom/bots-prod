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
2. **§4.23-H is CLOSED — ф1а `conveyor-2-brain-pack` shipped and was Post-worked 2026-07-13**
   (`7ccca6e0`..`fcbcde3b`; plan + hand-off deleted, `git log` is the archive). You inherit:
   the brains now tell the truth about their tools (item 1), the ❓/⚠️/💬 markers and the list
   threshold each have ONE home (items 4·7), the QA assistant carries `uzbek-latin.md` (item 2),
   and the Uzbek Latin-script guarantee is CODE, not prose — `libs/core/uzbek_latin.py::
   guard_uzbek_latin` at TWO seams (`LabIntakeService.record()` and `libs/flows/brain_dialog.py`,
   body + `[[TOAST:]]`, when the turn's OUTPUT-LANGUAGE is `uz`; item 8). **What this means for
   ф2:** `brain_dialog` now rewrites the Uzbek `body`/`toast` BEFORE they are sent — so when you
   capture a turn, decide (and write into the design) whether the stored `payload` keeps what the
   model WROTE or what the person SAW. They are not the same string ≈1/3 of Uzbek runs, and
   `uzbek_latin_guard_fired` (INFO, with `original`+`latinized`) is where the difference lives
   today. The dry card `libs.core.uzbek_latin` records the two seams and what must NEVER be
   guarded (`[[FACTS:]]` — machine JSON, DB-cross-checked, carries the girl's Russian name).
3. `libs/llm/engine/claude_process_manager.py` — `_read_brain` (prompt assembly) and the `send`
   path; `libs/llm/engine/normalizer_surface.py` (the `SurfaceConfig` registry: every surface is
   one row, and that is where a capture hook sees them all).
4. `.claude/rules/database.md` §18–20 (the `candidate_events` precedent: append-only + JSONB
   payload evolution) and §15–19 (migrations).
5. `tests/libs/llm/engine/test_brain_corpus_integrity.py` — the ф1 Post-work locks. If you add a
   surface or a common fragment, these are the tests that will speak to you.

## GOTCHAS (carried from ф1 + ф1а — they cost real time)
- **A finished reviewer WORKTREE reds the suite.** `dev-post-work` §6 dispatches mutating reviewers
  into `.claude/worktrees/`, and every repo-wide source-grep drift-lock (`Path(".").rglob("*.py")`)
  then walks those COPIES of the repo: ф1а's step-7 verify went «3 failed» with nothing wrong in the
  diff (`test_lab_registry_extinct`, 2× `test_drift_locks_s14`). Remove each worktree the moment its
  agent returns — `git worktree remove --force <path>` + `git worktree prune` — BEFORE re-running
  the suite, then delete the merged `worktree-agent-*` branches.
- **`git add` + `git commit` must be SEPARATE Bash calls** — the `require-selfverify.sh` hook blocks
  a combined stage+commit ("hides plan/design docs from this gate").
- **The dev bot must be RESTARTED to load a brain edit** (brains are read at APP-scope manager
  construction). A bot found running at session start may be days old.
- **A brain edit is not a guarantee.** ф1а measured it: the model slips a Cyrillic character into
  its Uzbek line ≈1 run in 3 even when the rule names the exact failing case verbatim. If ф2 needs a
  property to HOLD (not merely to be asked for), it belongs in code at a seam — and its test oracle
  must come from somewhere other than the code under test (`unicodedata`, a table, a second
  implementation), or it will only confirm its own blind spot.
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
- The §4.23-H items are CLOSED, not merely disposed: items 1/2/4/7/8 SHIPPED in **ф1а
  `conveyor-2-brain-pack`** (Post-worked 2026-07-13, `7ccca6e0`..`fcbcde3b`); item 3 DONE
  (Г-variant-A); item 5 → Конвейер-3; item 6 (the `CommonRule` StrEnum / folding QA into the
  surface registry) → still right before ф5. None of them is ф2's job.
- **Still prose-only, by design, after ф1а:** the QA assistant's Uzbek (it has no `brain_dialog`
  seam to guard at) — the brain rule instructs, code does not enforce, and the measured slip is
  ≈1/3 of runs. Named honestly in `docs/system/libs/llm/engine/surfaces.md`. Not a ф2 mandate;
  if the owner wants it closed, it needs a seam of its own.
- Probe 7 (a named weekday resolves to the wrong date) stays RED — by decision it is fixed in **ф6**
  as code-composed calendar dates (design §4.22-1a); ф1's probe 7 is its regression test.
- `click` 8.3.1 carries CVE-2026-7246 (command injection in `click.edit()`, fixed in 8.3.3). It is
  transitive (uvicorn / deepeval), our code never imports click, `click.edit()` is never called →
  UNREACHABLE. Not bumped: dependencies were untouched by this phase and a lock change rides its own
  verification. Owner's call.
- process-observations: 2 rows appended at ф1's Post-work; **3 of the 4 ф1 rows are now APPLIED
  (owner chat go 2026-07-13, same session):** the `dev-ai-brain` «code-emitted literals intact»
  gate item · `dev-post-work` reviews the PHASE's commit range, never `main..HEAD` · METHOD.md
  gained the deterministic-oracle law. The brain-filename drift-lock: APPLIED as variant A
  2026-07-13 (owner go) — all 4 ф1 observation rows are now closed. The belt debt of that rewrite
  is OWNED by **ф1а `conveyor-2-brain-pack`** (seeded 2026-07-13, runs BEFORE this phase — its
  hand-off carries the belt mechanics; do not duplicate the run here).

## ⚠️ Owner — proposals (open after ф1а's Post-work; each: what · re-run · harden)
Every ф1 proposal in this block is now SHIPPED (ф1а, `7ccca6e0`..`fcbcde3b`) — the list below is
what is genuinely still open.
- **QA's Uzbek is the last prose-only surface.** `apps/qa/providers/qa_provider.py` carries
  `uzbek-latin.md`, but no code guard: the assistant has no `brain_dialog` seam, so nothing
  rewrites what it sends · re-run: ask the live assistant an Uzbek question and grep the reply for
  Cyrillic (ф1а's manual check came back clean once — n=1, and the measured slip is ≈1/3) · harden:
  give the QA answer path the same `guard_uzbek_latin` seam, or accept prose and say so (it is
  said, in `surfaces.md`). Owner's call — it is new work, not owed by any phase.
- **`click` 8.3.1 — CVE-2026-7246** (command injection in `click.edit()`, fixed in 8.3.3) ·
  re-run: `uv run pip-audit` · reachability VERIFIED unreachable at ф1а's Post-work: transitive via
  uvicorn/mcp/deepeval, our tree never imports click, `click.edit()` is never called · harden:
  `uv lock --upgrade-package click` — a one-line lockfile bump, but it touches every deploy, so it
  rides its own verification. Carried since ф1; third phase in a row. Owner's call.
- **process-observations: 2 new rows from ф1а's Post-work** (`⏳`, awaiting `/process-retro`):
  (a) `dev-post-work`'s own reviewer WORKTREES red the step-7 verify — they are created at §6 but
  swept only at §9, and every repo-wide `rglob` drift-lock walks the leftover copies (3 phantom
  failures this session, ~10 min to diagnose); (b) a guard's test oracle must never be the guard's
  own detector — item 8's oracle WAS `contains_cyrillic`, so it confirmed its own blind spot and
  251 of 507 Cyrillic codepoints leaked through green tests.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/2026-07-13-conveyor-2-capture-design.md`
(or fold into the existing design if the owner prefers §4.20 as-is; the map says ф2 has its own
Design stage). Tick Design here with its work-commit hash, then hand off to Plan.

## OUT of scope
- ANY doctor-conduit behaviour — tables, groups, dispatch, verdicts, messaging (ф4–ф9).
- The lab-enrich slice (ф3) — independent phase, do not merge it in.
- `context.expected` / the ОЖИДАЕТСЯ cheat-sheet — ф6.
- The §4.23-H open items — owner's decision, not ф2's mandate.
