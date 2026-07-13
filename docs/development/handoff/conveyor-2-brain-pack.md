# Hand-off — conveyor-2-brain-pack (ф1а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф1а conveyor-2-brain-pack".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — **§4.23-H is this
phase's whole spec** (items 1 · 2 · 4 · 7 + the belt), §4.23-A map row ф1а is its goal/budget.
There is NO separate design doc — the map convention: §4.x is the spec, the Plan reads only its
slices. (The design is MULTI-PHASE: it lives until ф9's Post-work. Do not delete it.)
**Plan:** `docs/development/plans/2026-07-13-conveyor-2-brain-pack-plan.md` (READ FIRST at
Execute — 6 tasks; draft wording per brain edit + binding tokens; TDD for the QA change).

## Checklist
- [x] Design · commits `e9542ae5` (§4.23-H authored at ф1 Post-work) · `06d53095` (item 3 closed
      by Г-variant-A; item 7 added) · `f3ad8ea0` (scope measured) — owner approved the phase scope
      in chat 2026-07-13 («да сей»).
- [x] Plan · commit `20ee458b` (self-verify gate 16/16 PASS·N/A; ledger in the same commit)
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Close the ф1 residue in ONE eval-belt run: three lies inside live brain prompts + the QA
script gap — and, riding the same run, the **belt debt of Г-variant-A** (the 2026-07-13 citation
rewrite `06d53095`: 39 sites in 12 brain files went from filenames to «Title» form, verified only
mechanically so far). Budget ~6–8 tasks. Everything here is an OWNER-DECIDED fix — do not
re-litigate the decisions, only phrase and verify them.

## LOCKED decisions (owner, 2026-07-13 — never re-open)
- The four §4.23-H work items below ARE the scope; purchase-control wiring (item 5 → Конвейер-3),
  the `CommonRule` enum (item 6 → right before ф5) and probe-7 dates (§4.22-1a → ф6) are OUT.
- Brain-text verbatim wording is written at Execute — legitimate per `dev-ai-brain` §Lifecycle:
  the design pins the decisions per file (§4.23-H) AND the belt guards behaviour with a «до»
  baseline (see The Belt below). Improvising LOGIC stays forbidden.
- «2+» wins the list-threshold conflict (item 7): the brain's own worked example
  (`3-examples.md` §An addition) outputs a TWO-item numbered list — behaviour already lives at
  2+; the «3+» line is the wrong side.
- Belt baseline = ф1's «после» artifacts (NOT a fresh «до»): current brains = ф1-after + the
  literal restores (`3663b1e4`) + Г-A (`06d53095`), and Г-A is exactly what this run must verify.

## The work items (each pinned to file + decision)
1. **Tools truth** — `ai/surfaces/potential-normalizer/CLAUDE.md`:
   - §Knowledge boundaries says «do not reach for tools — you have none here». FALSE on
     `MANAGER_ANALYSES`: the same assembled prompt (46k chars) carries `8-producer.md`'s orders to
     call `read_file`/`search_identity`/`link_by_passport`/`send_to_lab`/… (10 MCP tools, gated in
     `apps/potential/mcp_producer_tools.py` + the registry). `tools=""` in the config means «no
     SDK built-ins», not «no tools». Design-pinned sense: *you have no filesystem and no browsing;
     the tools you may call are the ones your surface's rules name (the «Producer» rules); on
     flows where no rule names a tool, you have none.*
   - §Output discipline says «exactly one of three things» — the producer flow mandates a FOURTH
     type, the confirm frame (`[[CONFIRM]]` + `[[TOAST:]]` + `[[FACTS:]]`). Scope the addition to
     the producer dialog; the three eager flows keep their three.
2. **❓/⚠️/💬 one home** — the 13th duplicate family (§4.23-B missed it; BOTH files ship in EVERY
   surface prompt): full definitions live in `ai/common/rules/dialog-output.md` §The question
   markers AND `ai/common/rules/conductor.md` step 3. Decision: the markers file KEEPS the
   definitions; conductor step 3 keeps the METHOD (collect every gap into one message, never a
   sequential interrogation) and only NAMES the markers. Same pass, smaller residues inside
   dialog-output.md: the label-bold format stated 3× (confirm frame · fact-sheet · Formatting
   vocabulary — the vocabulary section owns it); the never-mid-text law stated 2× (§The structural
   markers owns it, widened to all four markers).
   - ⚠️ **NOT a duplicate — VERIFIED at Plan (2026-07-13):** «Write in the sender's language»
     (confirm frame) vs «in the `OUTPUT-LANGUAGE` of this dialog» (TOAST) ARE two TRUE rules
     about two DIFFERENT objects — `libs/flows/brain_dialog.py:303-304` prefixes the prompt with
     the UI/config language (the toast's object) while `messaging.md` pins the confirm BODY to
     the sender's own words (a manager can WRITE Uzbek under a Russian UI — they then differ).
     The fix (plan Task 3 Step 5) NAMES the object each rule governs — never unify them
     (unifying would break the lab confirm). Do not re-derive this; the seam is already checked.
3. **List threshold** — `ai/surfaces/potential-normalizer/CLAUDE.md` §Style «Numbered lists only
   for 3+ independent items» contradicts `1-formatting.md` §2 «2+ → a numbered list». «2+» wins
   (LOCKED above): §Style drops its number and defers to the «List vs prose» rule (cite by Title —
   the corpus locks forbid filenames).
4. **QA Latin script** — `apps/qa/providers/qa_provider.py` (~line 34) builds `ClaudeProcessManager`
   directly with NO `common=` → the QA assistant answers managers in Uzbek
   (`ai/surfaces/qa-assistant/CLAUDE.md` §Language — «Uzbek → Uzbek, non-negotiable») with ZERO
   Latin-script rule. Fix: pass `common=(str(settings.ai_root / "common/rules/uzbek-latin.md"),)`
   into the ctor (verify the ctor signature + the Settings field in the file first). Add a
   provider test pinning the tuple by EQUALITY (mirror `tests/apps/lab/providers/` style — the
   opt-in `any(...)` form is a proven hole). The corpus dead-letter lock scans
   `apps/*/providers/*.py`, so the new include site registers automatically.
   - The belt does NOT cover QA. Verification is MANUAL: on the dev stand ask the QA assistant a
     question in Uzbek, assert the reply is 100% Latin (zero Cyrillic) — plus the tuple test.
   - QA bills the separate $200/mo Agent-SDK pool; the prompt grows ~1.2KB — negligible, but note
     it at Post-work (CLAUDE.md §Claude budget).
   - `libs/llm/engine/normalizer_surface.py` module docstring claims «Every Claude surface is now
     registered here» — false because of QA. Either route QA through a `build_qa_config` (makes it
     true) or fix the docstring; Plan decides, YAGNI leans docstring-only.
5. **THE BELT — the phase gate** (after ALL edits, never before):
   - Entry: `others/acceptance/METHOD.md` (ШАГ0 first — understand code+brains+DB 100% before any
     test; freshness: RESTART the dev bot, brains load at APP-scope construction) →
     `others/acceptance/conveyor-2/sweep/` (README = stand mechanics; `toolkit/` = 12 reusable
     drivers; `runs/` = artifacts).
   - Baseline: `runs/after/` + `runs/SUMMARY-compare.md` (ф1's «после», 11/12 PASS). Pass bar:
     every probe that passed there passes now. **Probe 7 stays RED** (named-weekday dates — ф6's
     regression test, design §4.22-1a). **Probe 3 runs on the LOCAL Bot API stand** (`logOut` →
     `compose.dev.yaml` → `run_dev_local.sh` → restore) — cloud-stand video intake dies on
     `FileNotFoundError` BY DESIGN.
   - This run closes the Г-A debt: record in the hand-off + the Г observation row
     (`docs/development/process-observations.md`, the 2026-07-12 «drift-lock asymmetric» row —
     append the belt evidence to its applied-note).

## READ-FIRST (in this order)
1. Design §4.23-H (the spec) + §4.23-A map row ф1а. Also §4.22 (the ф1 working principles bind
   every brain edit) and the §4.23-B dedupe precedent (how one-home merges were done).
2. `others/acceptance/METHOD.md` — ШАГ0 + КАТЕГОРИИ (incl. the NEW deterministic-oracle law) +
   ГРАБЛИ. Then `others/acceptance/conveyor-2/sweep/README.md` + `runs/SUMMARY-compare.md` (the
   two «what the belt caught» stories — a flaky oracle; a contradiction the old brain normalized
   away).
3. `.claude/skills/dev-ai-brain/SKILL.md` — the self-review gate closes EVERY brain commit. Mind
   the two NEW items born from ф1's failures: **interface tokens** (grep each backticked token's
   STABLE PREFIX — cut before placeholders — against apps/+libs *.py; a tone pass must never
   change a token's case: `OUTPUT-LANGUAGE:`, `TRANSLATE TO`, `[[FACTS:` keys, `"YYYY-MM-DD"`)
   and the CAPS exception (code-matched tokens keep their case — interface, not emphasis).
4. The three test guards that WILL run against your edits:
   `tests/libs/llm/engine/test_brain_corpus_integrity.py` (no `*.md` filename anywhere in the
   corpus · every cited «Title» must be a substring of a REAL heading — case-sensitive, articles
   included: «The fact-sheet accordion», not «Fact-sheet accordion» · no blank brain file) ·
   `tests/libs/flows/test_brain_dialog.py::test_brain_pins_code_injected_directives` +
   `::test_dialog_output_doc_pins_engine_markers` (directive/marker pins) ·
   `tests/apps/potential/providers/test_normalizer_brain.py` +
   `tests/apps/lab/providers/test_lab_providers.py` (tuple EQUALITY + content needles — the
   needle «conductor, not a button translator» lives in conductor.md; a rewording pass that kills
   it goes red, fix the PASS not the needle... unless the needle itself is the subject, then
   update test+text in the same commit with the reason).
0. The PLAN `docs/development/plans/2026-07-13-conveyor-2-brain-pack-plan.md` — the task list
   with per-edit draft wording, binding tokens, commands and pass bars. It quotes the current
   file text next to every edit; items 1–4 below are its ground truth.
5. `.claude/skills/dev-execute/SKILL.md` (you are at Execute) — TDD per task, commit each green
   task, pathspec commits; the standing rule holds: every decision is already in §4.23-H +
   LOCKED above + the plan's Clarify log — nothing to ask.

## GOTCHAS (ф1 + this week — all cost real time)
- **The dev bot must be RESTARTED to load a brain edit** (APP-scope construction). A bot found
  running at session start may be days old — «фикс в дереве ≠ фикс в процессе».
- **Probe 3 / video: LOCAL Bot API stand only** (see The Belt). Everything else runs on the cloud
  stand.
- **A fabricated callback cannot reach a handler** lacking `@flags.callback_answer(pre=False)` —
  `CallbackAnswerMiddleware(pre=True)` pre-answers against real Telegram and a made-up id 400s;
  drive ✍️ flows by writing the FSM `waiting_input` state directly (driver limit, not a bug).
- **Fixtures:** `period_started` is a ReasonCode, NOT an EventType · `contact_passports.doc_type`
  is a closed Literal (`booklet`/`id_card`/`international`), anything else dies loud in
  `passport_repo.py` BEFORE Claude · HISTORY renders only the CURRENT cycle (a backdated event is
  invisible while STATE shows its effect) · the lab anti-fraud duplicate guard fires FIRST — every
  run's assets need a fresh random tail (`content_hash` = raw SHA-256) · a dev restart flushes
  Redis → topics recreate with NEW thread_ids, re-create fixtures and take ids from output.
- **NOT `source .env`** (prod DATABASE_URL → DNS fail). Vision/DI scripts: `source toolkit/env.sh`;
  pure-DB scripts: `env -i HOME=$HOME PATH=$PATH ENV=test uv run python …`.
- **A parallel owner session commits to `master` in the same checkout** — every commit uses
  `git commit -- <paths>` (explicit pathspec), stage and commit as SEPARATE Bash calls (the
  ledger-gate hook reads the STAGED file).
- **Tone/rewording passes are where brains die:** ф1's «tone-only» T11 lowercased three
  code-contract literals and the belt (outcome-graded) saw nothing. The pin tests now catch the
  known ones; for anything NEW you touch, run the dev-ai-brain gate for real.
- The full suite is the ONE canonical test command: `pytest tests/` (~30s). Green claim = full
  suite, never a subset.

## Plan-session findings Execute must know (2026-07-13)
- The QA pin test is PROVEN RED today: a live probe showed
  `QAProvider().process_manager(get_settings(), MagicMock())._common == ()` and the
  «Uzbek is written in Latin script» needle absent from `_system_prompt`. Plan Task 4 is a
  clean RED→GREEN.
- `others/` is gitignored — belt artifacts (`runs/pack/` + `runs/SUMMARY-pack-compare.md`) are
  NOT committed; the hand-off's verdict table + paths are the durable evidence (plan T5 Step 10).
- Verified «Title» citation targets for every planned citation are listed in the plan's
  Clarify #5 — copy heading text verbatim (case + articles; the lock is case-sensitive).
- The e2e harness EXCLUDES `QAProvider` (`tests/mock_server/e2e_harness.py:64`) — the QA change
  has zero e2e blast radius; the dead-letter lock picks up the new include site automatically
  (`_wired_fragments` scans `apps/**/providers/*.py`).

## NOT DONE / residual (mandatory)
- Execute not started — no brain file, no code, no belt run touched yet (Plan session wrote only
  the plan + ledger + this hand-off + the backlog row).
- The Г-A belt debt is OWNED by this phase (The Belt above) — until its run, the 2026-07-13
  citation rewrite is verified mechanically only.
- Probe 7 stays RED through this phase by design (ф6).
- `click` 8.3.1 CVE-2026-7246: transitive, unreachable (no click import anywhere; `click.edit()`
  never called), deps untouched — owner's call, carried from ф1.
- process-observations rows appended this Plan session: 0 — honest zero (no broken/stale rule or
  skill encountered; the gates and skills behaved as written).

## NEXT
Execute — invoke `dev-execute` → work the plan
`docs/development/plans/2026-07-13-conveyor-2-brain-pack-plan.md` task by task (T1→T2, T3/T4
parallel-safe, T5 the belt strictly after ALL edits, T6 bookkeeping). Then Post-work (which
deletes this hand-off + the plan + the backlog row and re-points ф2 to start).

## OUT of scope
- Wiring `purchase-control.md` (Конвейер-3) · the `CommonRule` StrEnum + builder refactor (right
  before ф5) · §4.22-1a calendar dates / probe 7 (ф6) · ANY ф2+ work (`brain_dialogs`, capture
  seam) · the doctor brain (ф5) · qa-assistant beyond the one `common=` line · any render/template
  of existing screens · output-format standardization (owner-rejected, do not re-propose).
