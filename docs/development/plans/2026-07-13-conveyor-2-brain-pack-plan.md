# conveyor-2-brain-pack (ф1а) — Implementation Plan

**Goal:** Close the ф1 residue in ONE eval-belt run: fix three lies inside live brain prompts
(design §4.23-H items 1 · 7 · 4), give the QA assistant the Uzbek-Latin script rule (item 2),
and close the Г-variant-A belt debt by running the 12-probe belt against the ф1-after baseline.

**Architecture:** Brain-text edits in `ai/` (normalizer CLAUDE.md, `conductor.md`,
`dialog-output.md`) guarded by the corpus-integrity locks + directive/marker pin tests + the
eval belt; ONE Python change (a `common=` tuple in the QA provider) done TDD; ONE docstring
truth-fix. No new components, no migrations, no new flows.

**Tech stack:** markdown brains assembled by `_read_brain`
(`libs/llm/engine/claude_process_manager.py:117`); Dishka providers; pytest; the acceptance
belt (`others/acceptance/conveyor-2/sweep/probes.py`).

**Executor:** `dev-execute`, in main context, task by task. Subagents forbidden.

## Global constraints (copied from the hand-off / design — binding on every task)
- **Owner-LOCKED (never re-open):** scope = §4.23-H items 1·2·4·7 + one belt run. «2+» wins the
  list threshold. Belt baseline = ф1's «после» (`runs/after/`), NOT a fresh «до». Purchase-control
  wiring (item 5), the `CommonRule` enum (item 6), probe-7 dates (§4.22-1a) are OUT.
- **Brain text is written at Execute** (dev-ai-brain §Lifecycle path b: design pins decisions per
  file; the belt guards behaviour). This plan carries DRAFT wording per edit — the executor may
  re-phrase, but the pinned MEANING, the citation targets and the byte-exact interface tokens
  below are binding. Improvising LOGIC is forbidden.
- **Interface tokens — byte-identical, never re-cased** (dev-ai-brain gate; pins in
  `tests/libs/flows/test_brain_dialog.py`): `` `OUTPUT-LANGUAGE: ru|uz` `` and
  `` `TRANSLATE TO <LANGUAGE>` `` in the normalizer CLAUDE.md; `[[CONFIRM]]`, `[[TOAST:`,
  `[[FACTS:`, `[[PHOTO:` in `dialog-output.md`; the needle
  `conductor, not a button translator` in `conductor.md` line 3.
- **Corpus locks** (`tests/libs/llm/engine/test_brain_corpus_integrity.py`): NO `*.md` filename in
  any loadable brain file; every cited «Title» followed by `rule/rules/section/§` must be a
  case-sensitive substring of a REAL heading; no blank brain file.
- **§4.22 style principles** bind every brain edit: calm imperatives with a one-phrase WHY, no
  CAPS emphasis (block labels/acronyms/code tokens excepted), explicit scope on every rule,
  every file ≤ 200 lines.
- **Test command (green claims):** full `pytest tests/` (~30 s). Subsets only for the edit loop.
- **Commits:** pathspec only (`git commit -- <paths>`), stage and commit as SEPARATE Bash calls
  (a parallel owner session may hold its own staging; the ledger-gate hook reads the STAGED file).
- **Task budget:** 6 tasks (hatch at 16).

## READ FIRST (executor, in this order)
1. The hand-off `docs/development/handoff/conveyor-2-brain-pack.md` (LOCKED decisions + gotchas).
2. Design `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-H (the spec),
   §4.22 item 2 (style principles), §4.23-B (dedupe precedent), §4.23-A row ф1а.
3. `.claude/skills/dev-ai-brain/SKILL.md` — its Self-review gate closes Tasks 1–3.
4. `others/acceptance/METHOD.md` (ШАГ0 + oracles + грабли) + `others/acceptance/README.md`
   (stand mechanics) + `others/acceptance/conveyor-2/sweep/runs/SUMMARY-compare.md` (baseline).

## Skill audit trail (dev-plan §2)
- READ `python-idioms` — the one .py change + test follow it (pathlib, f-strings, no anti-idioms).
- READ `error-handling-patterns` — confirmed: no new error path; `_read_brain` already fails loud
  (FileNotFoundError / ValueError) on a bad `common` path, which is the wanted behaviour.
- READ `structured-logging` — confirmed: no new/changed runtime flow → no new events (provider
  construction is APP-scope wiring, not a flow; prompt/reply logging already exists:
  `brain_dialog_turn`, `claude_process_started`). `logging.md` §4 not triggered.
- READ `python-testing-strategies` — the new pin test mirrors the boundary-mock pattern; NOTE:
  this repo runs pytest-asyncio AUTO mode (`testing.md` §1) overriding the skill's strict-mode
  default; the new test is sync anyway.
- READ `dry` (probe run + registry + `docs/system/dry-symbols/qa.md` shard — no provider symbols
  there; registry has no QA-provider card). See REUSE-CATALOG line in the gate.
- READ `dev-ai-brain` — lifecycle path b applies; gate items copied into Tasks 1–3.
- SKIP `python-layered-architecture` — no new module/layer; one kwarg inside an existing provider.
- SKIP `python-design-patterns` — no new abstraction/class (H item 6 refactor explicitly OUT).
- SKIP `async-python-patterns` — `QAProvider.process_manager` is sync; no task/concurrency change.
- SKIP `telegram-features` / `mock-telegram-server` — no handlers/keyboards/FSM/mock changes.
- SKIP `postgres-patterns` — zero SQL (no migrations; `applied == 36` count untouched).
- SKIP `redis-patterns` — no Redis change (the ctor's `session_store` arg is untouched).
- SKIP `fastapi-patterns` — no api/ routes touched.
- SKIP `test-quality` — no complex business logic; pin tests + belt only (its own "when NOT").
- SKIP `python-performance` — construction-time file read, +~1.2 KB prompt; no hot path.
- SKIP `docker-patterns` / `docker-networking-images` — no deployment/compose change (the local
  Bot API stand procedure is an existing recipe, followed not modified).
- SKIP `context7` — no external library API is newly exercised (see the ledger below).

## External-API verification ledger (dev-plan §3)
No new external library surface is touched. The single .py change adds a kwarg to an IN-REPO
ctor; the new test constructs the provider exactly as the neighbouring green tests do.
- `ClaudeProcessManager.__init__(..., common: tuple[str, ...] = ())` — in-repo, read at
  `libs/llm/engine/claude_process_manager.py:162-201`; `common` consumed by `_read_brain`
  (`:117-140`, appends each file's text, fails loud on a missing path).
- `Settings.ai_root -> Path` — in-repo property, `libs/core/config.py:130` (`REPO_ROOT / "ai"`);
  same expression already used at `apps/potential/providers/normalizer.py:61`.
- `unittest.mock.MagicMock` as the redis arg — proven in the consumer's shape by a live probe at
  Plan time (constructed `QAProvider().process_manager(get_settings(), MagicMock())` — it built
  and exposed `_common == ()`), and by the existing green
  `tests/apps/qa/providers/test_qa_provider_model.py:13`.
No constructor/error/retry/schema surface of any third-party SDK changes → nothing to verify via
context7; no unverifiable-at-Plan deferrals.

## Norms & safeguards
- Naming: no new public symbols except one test function (name states the behaviour:
  `test_qa_provider_attaches_uzbek_latin_common`).
- Errors: none added; a mistyped fragment path must CRASH the provider at first resolution
  (fail-loud is the contract, cf. `claude_pools.py`); the new test would catch it first.
- Logging: no new events (see audit trail). The belt and the QA check read the EXISTING
  `brain_dialog_turn` / `claude_process_started` log lines as evidence.
- Security: no user input, no SQL, no secrets. Fragment paths are repo-internal constants.
- Migrations/rollback: none. Every task is a plain git revert away; brains are text.
- Invariant that must not break: assembled prompts keep all pinned needles (see Global
  constraints) — the full suite enforces this after every task.
- The dev bot must be RESTARTED before the belt (APP-scope brain construction — «фикс в дереве ≠
  фикс в процессе»).
- NOT `source .env` (prod DATABASE_URL). Vision/DI scripts: `source others/acceptance/toolkit/env.sh`;
  pure-DB: `env -i HOME=$HOME PATH=$PATH ENV=test uv run python …`.

## Clarify log (all closed — Plan asks the owner nothing)
1. *Are «sender's language» (confirm) and «OUTPUT-LANGUAGE» (toast) one rule in two vocabularies?*
   → NO — verified at Plan: `libs/flows/brain_dialog.py:303-304` prefixes the prompt with
   `OUTPUT-LANGUAGE: {deps.output_language or current_lang()}` (the UI/config language — the
   toast's object), while `ai/common/rules/messaging.md` pins the confirm BODY to the sender's
   own words («he verifies his own words; translation happens after ✅»). A manager can WRITE in
   Uzbek while her UI is Russian — the two objects then differ. Fix = NAME each rule's object
   (Task 3); unifying them would break the lab confirm. (Matches the hand-off's ⚠️ warning.)
2. *`normalizer_surface.py` docstring: route QA through a `build_qa_config` or fix the docstring?*
   → Docstring-only. YAGNI; §4.23-H item 6 explicitly parks the builder/StrEnum refactor for
   right before ф5 (owner disposition 2026-07-13).
3. *Where do the new belt artifacts live?* → `runs/pack/` + a NEW `runs/SUMMARY-pack-compare.md`.
   `runs/after/` and `runs/SUMMARY-compare.md` are the BASELINE record — never overwritten.
4. *Does the QA `common=` addition change any container graph / test container?* → No: the kwarg
   is inside the ctor call, `QAProvider.process_manager`'s signature is unchanged; the e2e
   harness EXCLUDES `QAProvider` (`tests/mock_server/e2e_harness.py:64`) and mocks the manager;
   the two existing QA provider tests construct through the unchanged method.
5. *Citation targets (case-sensitive heading substrings, verified at Plan):* «Producer» ⊂
   `# Producer — sending a girl to a lab (ROLE: producer)` · «The confirm frame» ⊂
   `## The confirm frame` · «List vs prose» ⊂ `## 2. List vs prose` · «The question markers» ⊂
   `## The question markers — fixed, never improvised` · «Formatting vocabulary» ⊂
   `## Formatting vocabulary` · «Conductor» ⊂ `# Conductor — how an operator reasons` ·
   «Messaging» ⊂ `# Messaging — the shared composer`. (ф1's live bug: «Fact-sheet accordion»
   missed the article — always copy the heading text.)
6. *QA belt coverage?* → The belt does NOT cover QA. QA verification = the tuple-equality test +
   a MANUAL Uzbek round-trip on the dev stand (Task 5 step 8).

## Task graph
- Task 1 → Task 2 (same file, sequential) — normalizer `CLAUDE.md`.
- Task 3 `[P]` with 1–2 (different files) — `conductor.md` + `dialog-output.md`.
- Task 4 `[P]` with 1–3 — QA provider (code) + docstring + spec sync.
- Task 5 after 1–4 ALL committed — THE BELT (never before all edits are in).
- Task 6 after 5 — bookkeeping (Г row, design dispositions, hand-off/backlog).

---

### Task 1 — Normalizer brain stops lying about tools; CONFIRM joins the declared output set (§4.23-H item 1)

**Files:**
- Modify: `ai/surfaces/potential-normalizer/CLAUDE.md` (§Knowledge boundaries, lines 18–22;
  §Output discipline, lines 24–32)

**Interfaces:** none (prose). Later tasks rely on the file still carrying the backticked
`` `OUTPUT-LANGUAGE: ru|uz` `` and `` `TRANSLATE TO <LANGUAGE>` `` literals in §Language.

- [ ] **Step 1: Baseline green.** Run: `pytest tests/libs/llm/engine/ tests/libs/flows/test_brain_dialog.py tests/apps/potential/providers/ -q` → expect PASS (this is the guard set the edit must keep green).
- [ ] **Step 2: Edit §Knowledge boundaries.** Pinned meaning (design §4.23-H-1): *no filesystem,
  no browsing; the tools you may call are the ones your surface's rules name (the «Producer»
  rules); on flows where no rule names a tool, you have none.* Draft (re-phrase allowed, meaning
  + citation binding):
  > You know what your rules and the blocks above tell you, and nothing else. You have no
  > filesystem and no browsing. The tools you may call are the ones your own rules name — the
  > «Producer» rules name them for the 🧪 producer dialog; on a flow where no rule names a tool,
  > you have none. When the input is ambiguous, ask; a plausible guess written into a card
  > becomes a fact that nobody can trace back to a guess.
- [ ] **Step 3: Edit §Output discipline.** Add the FOURTH reply type, scoped to the producer
  dialog; the three eager flows keep their three. Draft:
  > On this surface your reply is exactly one of the following — the first three on every flow,
  > the fourth only in the 🧪 producer dialog (ROLE: producer): …(items 1–3 unchanged)…
  > 4. **A confirm frame** — when you are ready to commit a send, a reschedule, a close or a
  >    message: the shared «The confirm frame» rule, markers included.
- [ ] **Step 4: dev-ai-brain gate on the diff.** House structure intact; calm prose; no new CAPS;
  interface-token grep — `grep -n "OUTPUT-LANGUAGE:\|TRANSLATE TO" ai/surfaces/potential-normalizer/CLAUDE.md`
  → both literals present, case intact; no `*.md` name introduced (`grep -n "\.md" <file>` → empty).
- [ ] **Step 5: Full suite.** Run: `pytest tests/` → expect all pass (corpus locks resolve
  «Producer» + «The confirm frame»; directive pins hold).
- [ ] **Step 6: Commit (stage, then commit — separate calls).**
  `git add ai/surfaces/potential-normalizer/CLAUDE.md` then
  `git commit -m "brain(ф1а T1): normalizer tools truth + confirm joins the declared output set (§4.23-H-1)" -- ai/surfaces/potential-normalizer/CLAUDE.md`

**DoD:** §Knowledge boundaries no longer claims «you have none here» on a prompt that also ships
`8-producer.md`'s tool orders; §Output discipline declares the confirm type scoped to the
producer; full suite green. **Risk/rollback:** prose-only; `git revert` the commit.

### Task 2 — List-threshold contradiction: «2+» wins (§4.23-H item 7)

**Files:**
- Modify: `ai/surfaces/potential-normalizer/CLAUDE.md` (§Style, line 52)

- [ ] **Step 1: Edit §Style.** Replace `Numbered lists only for 3+ independent items.` with a
  deferral that carries NO number (LOCKED: 2+ lives in its one home, `1-formatting.md` §2, whose
  worked example in `3-examples.md` §An addition already outputs a two-item list). Draft:
  > Markdown sparingly: **bold** for key terms. Whether to number a list is the «List vs prose»
  > rule.
- [ ] **Step 2: Verify no stray thresholds.** Run:
  `grep -rn "3+\|2+" ai/surfaces/potential-normalizer/ ai/common/rules/` → the ONLY list-threshold
  statement left is `1-formatting.md` §2's «2+».
- [ ] **Step 3: Full suite.** Run: `pytest tests/` → PASS («List vs prose» resolves to the real
  heading `## 2. List vs prose`).
- [ ] **Step 4: Commit.** `git add ai/surfaces/potential-normalizer/CLAUDE.md` then
  `git commit -m "brain(ф1а T2): list threshold — one home, §Style defers to «List vs prose» (§4.23-H-7)" -- ai/surfaces/potential-normalizer/CLAUDE.md`

**DoD:** grep in Step 2 shows one threshold statement corpus-wide. **Risk/rollback:** trivial revert.

### Task 3 — ❓/⚠️/💬 one home + dialog-output residues + name-the-object (§4.23-H item 4) `[P]`

**Files:**
- Modify: `ai/common/rules/conductor.md` (step 3, lines 13–17)
- Modify: `ai/common/rules/dialog-output.md` (§The confirm frame lines 23–43; §The structural
  markers lines 44–47; §The question markers lines 67–75; §The fact-sheet accordion lines 61–65)

**Binding constraints:** keep byte-exact `[[CONFIRM]]`, `[[TOAST:`, `[[FACTS:`, `[[PHOTO:`
literals in `dialog-output.md` (pin `test_dialog_output_doc_pins_engine_markers`); do NOT touch
`conductor.md` line 3 (needle `conductor, not a button translator`); `messaging.md` is NOT edited.

- [ ] **Step 1: conductor.md step 3 — keep the METHOD, only NAME the markers.** Draft:
  > 3. **Act or ask — in one message.** If you can act, act through your own tools. If anything
  >    is missing or unclear, collect every missing or unclear point into one message, each
  >    marked ❓, ⚠️ or 💬 — their meanings are the «The question markers» rule. Never a
  >    sequential interrogation — one message covers all the gaps you can see.
- [ ] **Step 2: dialog-output.md §The question markers stays the definitions' home.** Tidy its
  method pointer: `Collect every gap into one message (conductor step 3); …` → `Collect every
  gap into one message — the method is the «Conductor» rule step 3; a mandatory gap blocks the
  confirm, an optional one does not.` (blocking semantics = definition side, stays here).
- [ ] **Step 3: label-bold — «Formatting vocabulary» owns it (3× → 1×).**
  - Confirm frame bullet: `Each fact on its own line as «label: value» — **bold** the label
    before the colon, the value stays plain (*italic* only for a secondary aside, …)` →
    `Each fact on its own line as «label: value», formatted per the «Formatting vocabulary»
    rule (*italic* only for a secondary aside, e.g. a "moved from …" note). An emoji per line is
    your choice.`
  - Fact-sheet accordion: `Format it exactly like the confirm frame: on «label: value» lines the
    label before the colon is **bold**, everything else stays plain; emojis are welcome; …` →
    `Format it exactly like the confirm frame — «label: value» lines per the «Formatting
    vocabulary» rule; emojis are welcome; extra bold only for a truly critical fact the manager
    must not miss.` (`#хэштег` sentence stays.)
  - §Formatting vocabulary itself: UNCHANGED (it is the owner).
- [ ] **Step 4: never-mid-text — §The structural markers owns it, widened to all four (2× → 1×).**
  - §The structural markers opening: make the law explicitly cover all four markers. Draft:
    > Four markers exist: `[[CONFIRM]]`, `[[TOAST: …]]`, and the two below. Every marker lives
    > on its own line — the code strips these lines from the shown message; a marker inside
    > running text is not parsed and leaks to the person. This holds for all four markers, on
    > every surface.
  - Confirm frame `[[CONFIRM]]` bullet: DROP `Never put the marker mid-text;` (now owned above);
    KEEP `never end a non-confirm turn with it` (confirm-specific semantics, not the mid-text law).
- [ ] **Step 5: name-the-object (NOT a merge — Clarify #1).**
  - Confirm frame `Write in the sender's language.` → `The confirm text is in the sender's own
    language — he verifies his own words; the translation to the other side happens after ✅
    (the «Messaging» rule).`
  - TOAST bullet: keep `in the `OUTPUT-LANGUAGE` of this dialog (the person's ui language)` and
    add the contrast, e.g. `— the toast is always the ui language, even where the confirm body
    shows the sender's words.` (`OUTPUT-LANGUAGE` backticks + case intact.)
- [ ] **Step 6: dev-ai-brain gate on the diff.** Marker literals grep:
  `grep -n "\[\[CONFIRM\]\]\|\[\[TOAST:\|\[\[FACTS:\|\[\[PHOTO:" ai/common/rules/dialog-output.md`
  → all four present; `grep -n "conductor, not a button translator" ai/common/rules/conductor.md`
  → line 3 intact; no `*.md` names; calm prose; explicit scopes.
- [ ] **Step 7: Full suite.** Run: `pytest tests/` → PASS (marker pins + corpus locks + the
  «[[CONFIRM]]»/«[[TOAST:» needles in `test_normalizer_brain.py` / `test_lab_providers.py` hold).
- [ ] **Step 8: Commit.** `git add ai/common/rules/conductor.md ai/common/rules/dialog-output.md`
  then `git commit -m "brain(ф1а T3): question markers one home + label-bold/mid-text residues + confirm-vs-toast objects named (§4.23-H-4)" -- ai/common/rules/conductor.md ai/common/rules/dialog-output.md`

**DoD:** full ❓/⚠️/💬 definitions exist in exactly ONE file (`dialog-output.md`); label-bold
format stated once (§Formatting vocabulary); mid-text law stated once (§The structural markers,
covering four markers); confirm-language and toast-language rules each NAME their object; suite
green. **Risk/rollback:** these two files ship in EVERY surface prompt — the belt (Task 5) is the
behaviour gate; revert by commit if any probe regresses.

### Task 4 — QA assistant gets the Uzbek-Latin rule; engine docstring stops lying (§4.23-H item 2) `[P]`

**Files:**
- Test (create): `tests/apps/qa/providers/test_qa_provider_common.py`
- Modify: `apps/qa/providers/qa_provider.py` (ctor call, after line 42)
- Modify: `libs/llm/engine/normalizer_surface.py` (module docstring, lines 1–12)
- Modify: `docs/system/libs/llm/engine/surfaces.md` (spec sync — see Step 6)
- Modify (AMENDED at Execute 2026-07-13): `docs/system/dry-symbols/*.md` — the 6 generated
  shards. The docstring edit above adds 6 lines, so every symbol in `normalizer_surface.py`
  shifts its recorded `file:line`; `test_committed_shards_match_code` goes RED until the shards
  are regenerated (`uv run python -m tooling.dry.symbols.build_symbols`) and committed WITH the
  change. The other five shards move only their `generated: <sha>` provenance stamp (symbol
  counts unchanged: libs 434/189/245). Mechanical, no semantic content — it rides T4's commit.

**Interfaces:** consumes `Settings.ai_root: Path` (`libs/core/config.py:130`) and
`ClaudeProcessManager(common: tuple[str, ...])` (`claude_process_manager.py:172`). Produces: the
QA assembled prompt now ends with `ai/common/rules/uzbek-latin.md` content; the dead-letter lock
(`test_brain_corpus_integrity.py::_wired_fragments`, scans `apps/**/providers/*.py`) picks up the
new include site automatically.

- [ ] **Step 1: Write the failing test** (equality pin — mirrors
  `tests/apps/lab/providers/test_lab_providers.py:122`; the opt-in `any(...)` form is a proven hole):

```python
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from apps.qa.providers.qa_provider import QAProvider
from libs.core.config import get_settings


def test_qa_provider_attaches_uzbek_latin_common() -> None:
    # §4.23-H item 2: the QA assistant answers managers in Uzbek (its
    # CLAUDE.md §Language — «Uzbek → Uzbek, non-negotiable») and must carry
    # the Latin-script rule like every other Uzbek-writing surface. Pinned
    # by EQUALITY (ф1 lesson: an `any(...)` pin only guards the fragments
    # somebody remembered to name).
    get_settings.cache_clear()
    mgr = QAProvider().process_manager(get_settings(), MagicMock())
    assert [Path(c).name for c in mgr._common] == ["uzbek-latin.md"]
    # The rule's CONTENT reached the prompt, not merely its path.
    assert mgr._system_prompt is not None
    assert "Uzbek is written in Latin script" in mgr._system_prompt
```

- [ ] **Step 2: Run it — expect FAIL.**
  Run: `pytest tests/apps/qa/providers/test_qa_provider_common.py -q`
  Expected: `AssertionError` on `[] == ['uzbek-latin.md']` (proven RED at Plan time: a live
  probe printed `common = ()` and `latin rule in prompt: False`).
- [ ] **Step 3: Minimal implementation.** In `apps/qa/providers/qa_provider.py`, add to the
  `ClaudeProcessManager(...)` call (after `disallowed_tools=DENY_ALL_FS,`):

```python
            # §4.23-H item 2: the assistant answers Uzbek managers in Uzbek —
            # it carries the shared Latin-script rule like every Uzbek-writing
            # surface (the belt does not cover QA; pinned by the equality test).
            common=(str(settings.ai_root / "common/rules/uzbek-latin.md"),),
```

- [ ] **Step 4: Run — expect PASS.**
  Run: `pytest tests/apps/qa/providers/ -q` → all pass (the two existing QA provider tests are
  construction-compatible: the method signature is unchanged).
- [ ] **Step 5: Fix the engine docstring** (`normalizer_surface.py` lines 6 + 11). Two edits:
  (a) in line 6 replace the words `Every Claude surface is now registered here` with
  `Every Claude surface except the QA assistant is registered here` (the rest of that sentence —
  `and built from its \`SurfaceConfig\`:` — and the surface enumeration stay as they are);
  (b) append this paragraph to the end of the docstring, before the closing `"""`:

```
The QA assistant is the one exception: it builds its manager directly
(apps/qa/providers/qa_provider.py) — its skills-plugin wiring has no
SurfaceConfig row; the builder/StrEnum refactor that would absorb it is
parked until right before ф5 (design §4.23-H item 6).
```

- [ ] **Step 6: Spec sync (`dev-system-spec`)** — `docs/system/libs/llm/engine/surfaces.md`: in
  the `uzbek-latin.md` sentence region (line ~62), record the QA include site so «every surface
  that writes Uzbek includes it» is documented as TRUE: add that the QA assistant attaches it via
  its direct ctor in `apps/qa/providers/qa_provider.py` (ф1а §4.23-H-2), not via the registry.
- [ ] **Step 7: Statics + full suite.** Run `/lint`-equivalent on changed files
  (`uv run ruff check apps/qa/providers/qa_provider.py libs/llm/engine/normalizer_surface.py tests/apps/qa/providers/test_qa_provider_common.py && uv run mypy apps/qa/providers/qa_provider.py libs/llm/engine/normalizer_surface.py tests/apps/qa/providers/test_qa_provider_common.py`)
  → clean. Then `pytest tests/` → PASS (incl. `test_no_common_rule_is_a_dead_letter`, which now
  also sees the QA site).
- [ ] **Step 8: Commit.**
  `git add apps/qa/providers/qa_provider.py tests/apps/qa/providers/test_qa_provider_common.py libs/llm/engine/normalizer_surface.py docs/system/libs/llm/engine/surfaces.md` then
  `git commit -m "fix(ф1а T4): QA assistant carries uzbek-latin.md (equality-pinned); engine docstring + spec tell the truth (§4.23-H-2)" -- apps/qa/providers/qa_provider.py tests/apps/qa/providers/test_qa_provider_common.py libs/llm/engine/normalizer_surface.py docs/system/libs/llm/engine/surfaces.md`

**DoD:** the pin test passes; QA prompt carries the Latin-script rule (+~1.2 KB — note for
Post-work's budget check, `CLAUDE.md` §Claude budget); docstring + spec state the QA exception /
inclusion truthfully. **Risk/rollback:** revert the commit; a wrong path fails loud at first QA
resolution AND in the test.

### Task 5 — THE BELT: one run over the whole pack vs the ф1-after baseline (+ the QA manual check)

**Files:**
- Create: `others/acceptance/conveyor-2/sweep/runs/pack/` (probe outputs, fixtures.json) and
  `others/acceptance/conveyor-2/sweep/runs/SUMMARY-pack-compare.md` (the comparison record).
  Baseline `runs/after/` + `runs/SUMMARY-compare.md` are READ-ONLY.

**Pass bar (LOCKED):** every probe that passed in `runs/after/` (1–6, 8–12) passes now;
**probe 7 stays RED** (ф6's regression test — record it unchanged, do not fix); probe 3 runs on
the LOCAL Bot API stand only. No edits to brains/code in this task — a failing probe is a STOP:
diagnose, fix in a NEW commit on the failing task's file, re-run that probe.

- [ ] **Step 1: ШАГ0 freshness.** Compare the bot's start time (first timestamped line of
  `others/acceptance/logs/bot.log`) with the Task 1–4 commit dates → RESTART regardless:
  kill the running uvicorn, `bash others/acceptance/run_dev.sh` (nohup, log to
  `others/acceptance/logs/bot.log`), confirm `ss -ltnp | grep 8080`.
- [ ] **Step 2: Env + canaries.** `source others/acceptance/toolkit/env.sh`; then
  `uv run python others/acceptance/conveyor-2/sweep/checks_selftest.py` → all checkers catch
  their canaries (a checker that cannot is false-green).
- [ ] **Step 3: Fixtures.**
  `uv run python others/acceptance/conveyor-2/sweep/probes.py setup --tag pack`
  (fresh random asset tails — the anti-fraud duplicate guard fires on content hash; take
  thread/lab ids from the OUTPUT, never from memory — a restart re-creates topics).
- [ ] **Step 4: Cloud probes.** Run probes 1, 2, 4–12 (`probes.py run N --tag pack`) in the
  BACKGROUND (a foreground Bash wrapper kills long vision dialogs at 120 s). One `prod.py`-style
  dialog at a time.
- [ ] **Step 5: Probe 3 on the LOCAL stand** (README §Local): compose.dev up →
  `curl ".../bot<DEV_TOKEN>/logOut"` → `run_dev_local.sh` → `probes.py run 3 --tag pack` →
  restore: local logOut → compose down → `run_dev.sh` (webhook re-registers itself).
- [ ] **Step 5a (AMENDED at Execute 2026-07-13 — the belt's STOP rule fired).** Probe 1 came back
  RED (`UQT (ОАК)` — the operator echoed the form's Cyrillic abbreviation). Diagnosed per METHOD's
  flaky-oracle law by re-taking BOTH sides with a freshened content hash (the anti-fraud guard keys
  on SHA-256): **ф1а brains 1 leak / 3 samples · ф1-after baseline 1 leak / 3 samples** — the same
  rate, so it is NOT a ф1а regression but a pre-existing stochastic hole that ф1's single «после»
  sample got lucky on (the baseline's leak was `bланki`, a Cyrillic-Latin MIXED word — a script slip
  the «scan it character by character» line does not reliably catch). The LOCKED pass bar still needs
  probe 1 green, so the fix goes into the rule's own home, `ai/common/rules/uzbek-latin.md` (a file no
  task named — hence this amendment): the transliteration REPLACES the original, never travels beside
  it; the scan runs inside every word, not only at its start. Prose cannot GUARANTEE it (dev-ai-brain
  first principle: guarantees live in the constraint layer) → the deterministic code guard is an OWNER
  PROPOSAL in the hand-off, not built here.
- [ ] **Step 6: Compare.** For each probe, diff `runs/pack/probe-NN.md` against
  `runs/after/probe-NN.md` → write `runs/SUMMARY-pack-compare.md` (ф1's SUMMARY-compare format:
  the per-probe table, the gate verdict line, what changed and why it is not a regression).
  Flaky-oracle law (METHOD.md): a probe whose verdict depends on the reader's luck cannot gate —
  rebuild the input past the threshold and re-take BOTH sides, as ф1 did for probe 2.
- [ ] **Step 7: Measurements.** Re-measure first-turn prompt weights
  (`others/acceptance/conveyor-2/sweep/token_weight.py`) + Gemini spend
  (`others/acceptance/toolkit/cost.py` before/after) → into the SUMMARY.
- [ ] **Step 8: QA manual Uzbek check (NOT a belt probe — the belt does not cover QA).** On the
  restarted cloud bot: enter the QA tab and ask an Uzbek question (drive via
  `others/acceptance/drive_flow.py` `say`/`click` — private-chat callbacks work with the driver),
  e.g. «Analizlar qachon topshiriladi?». Capture the reply from `bot.log`; oracle:
  `python -c "import sys; t=open('<reply.txt>').read(); assert not any('Ѐ'<=c<='ӿ' for c in t), 'Cyrillic leaked'"`
  → zero Cyrillic. Record the reply + verdict in the SUMMARY. (Burns one Opus call from the
  separate $200/mo Agent-SDK pool — negligible; note it.)
- [ ] **Step 9: Infra restored.** Cloud bot running (`run_dev.sh`), compose.dev down; evidence:
  `ss -ltnp | grep 8080` + webhook line in bot.log.
- [ ] **Step 10: No commit in this task.** `others/` is GITIGNORED (CLAUDE.md §Scratch) — the
  artifacts stay on disk exactly like ф1's `runs/after/`. The verdict table + artifact PATHS are
  cited in the hand-off at Task 6; that citation is the phase's durable evidence.

**DoD:** `runs/SUMMARY-pack-compare.md` exists with 11/12 PASS (probe 7 red, annotated), probe 3
taken on the local stand, QA reply 100 % Latin, weights + cost recorded, infra restored.
**Risk/rollback:** a regressed probe blocks the phase — fix forward on the offending file
(new commit), re-run that probe; never widen scope.

### Task 6 — Bookkeeping: the Г-A debt is closed on paper where it was opened

**Files:**
- Modify: `docs/development/process-observations.md` (the 2026-07-12 «drift-locked
  ASYMMETRICALLY» row, line ~130 — append to its applied-note)
- Modify: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (§4.23-H dispositions)
- Modify: `docs/development/handoff/conveyor-2-brain-pack.md` + `docs/development/backlog.md`
  (per `dev-hand-off`, at session end)

- [ ] **Step 1: Г row.** Append to the row's applied-note: belt evidence — the run tag
  (`runs/pack/`), date, the 11/12 verdict, «Г-A citation rewrite behaviour-verified — belt debt
  CLOSED» (the ⚠️ BELT DEBT sentence is thereby answered; keep the row's history intact, append
  only).
- [ ] **Step 2: Design dispositions.** In §4.23-H mark items 1 · 2 · 4 · 7 DONE with commit SHAs
  and the belt tag (mirror item 3's DONE format); note probe 7 still red by design (ф6).
- [ ] **Step 3: Hand-off + backlog** (invoke `dev-hand-off`): checklist Execute row + SHAs, belt
  verdict table + artifact paths, the QA budget note for Post-work (+~1.2 KB QA prompt — check
  the Usage «Agent SDK» line after deploy), NOT-DONE residuals (probe 7 → ф6; click CVE carried),
  `NEXT: Post-work`. Update the ф1а backlog row.
- [ ] **Step 4: Commit.** Stage the four docs, then
  `git commit -m "docs(ф1а T6): belt evidence recorded — Г-A debt closed; §4.23-H items 1·2·4·7 DONE" -- docs/development/process-observations.md docs/development/plans/2026-07-09-conveyor-2-doctor-design.md docs/development/handoff/conveyor-2-brain-pack.md docs/development/backlog.md`

**DoD:** the Г row carries the belt evidence; §4.23-H shows 1·2·3·4·7 done, 5→Конвейер-3,
6→pre-ф5; hand-off says NEXT: Post-work. **Risk/rollback:** docs-only.

---

## Knowledge-sync map (which skill syncs which file)
- `dev-ai-brain` — Tasks 1–3 edit the brains themselves; its Self-review gate runs inside each.
- `dev-system-spec` — Task 4 Step 6 syncs `docs/system/libs/llm/engine/surfaces.md` (the one
  spec carrying the «every surface that writes Uzbek includes it» claim).
- `dev-manager-skill` — N/A: no manager-visible feature change (managers already receive Uzbek;
  the script guarantee is not a feature the manager skills describe).
- Logging-events registries — N/A: no new events.
- `timezone.md` registry — N/A: no datetime code touched.

## Spec-coverage map
| Requirement (hand-off / design) | Task |
|---|---|
| §4.23-H item 1 — tools truth + confirm 4th type | Task 1 |
| §4.23-H item 7 — list threshold, «2+» wins | Task 2 |
| §4.23-H item 4 — markers one home + label-bold ×3 + never-mid-text ×2 + sender-vs-OUTPUT-LANGUAGE named | Task 3 |
| §4.23-H item 2 — QA uzbek-latin + equality pin + manual UZ check + docstring/spec truth | Task 4 (code) + Task 5 Step 8 (manual) |
| The belt — 12 probes vs ф1-after; probe 7 red; probe 3 local | Task 5 |
| Г-A belt debt recorded (observation row + hand-off) | Task 6 |
| Budget note (QA +1.2 KB, $200 pool) for Post-work | Task 4 DoD + Task 6 Step 3 |
| Hand-off/backlog integrity (`dev-hand-off`) | Task 6 |

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every §4.23-H item (1·2·4·7) + the belt + the Г-row duty maps to a task
  (see Spec-coverage map); terminology matches the design («one home», «equality pin», «belt»)
  and the code (`_common`, `_read_brain`, `ai_root`).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement and no orphan task; the one
  design fork (docstring vs builder) is closed in Clarify #2; Clarify log ends with nothing open.
- [x] GRANULARITY: PASS — 6 tasks, each independently rejectable (two brain files, one code
  change, one belt run, one bookkeeping pass); no placeholder text (draft wording given verbatim
  for every edit; the one allowed Execute freedom — re-phrasing — is the owner-locked lifecycle
  rule, with binding constraints listed).
- [x] DEPENDENCY: PASS — T1→T2 same-file sequential; T3/T4 `[P]` truly independent (disjoint
  files); T5 strictly after all edits (LOCKED «after ALL edits, never before»); T6 after T5. No
  migrations to split.
- [x] TESTABILITY: PASS — every task states the exact command + expected output (guard-set run,
  full `pytest tests/`, the RED→GREEN pin test, probe run/compare commands, grep oracles).
- [x] FRESH-EXECUTOR: PASS — exact paths + line numbers, current text quoted next to every edit,
  READ-FIRST list, stand recipes cited (probes.py docstring, README §Local), no repo knowledge
  assumed beyond the named files.
- [x] SAFETY: PASS — each task lists rollback (git revert; docs-only; belt STOP rule); the only
  irreversible-ish action (live belt spend ~$0.05–0.10 Gemini + Sonnet subscription turns) is
  flagged in T5 and is the phase's owner-ordered gate; prod untouched.
- [N/A] RELOCATIONS: N/A — no file is moved or renamed in this phase.
- [x] OBSERVABILITY: PASS — no new/changed runtime path (justified in the skill audit trail:
  provider construction is APP-scope wiring; prompt/reply capture already exists via
  `brain_dialog_turn` / `claude_process_started`, which T5 uses as its evidence source). No new
  events to name.
- [x] ERROR-SURFACING: PASS — no new prod-reachable error path; the one new failure mode (bad
  fragment path) crashes the provider at first resolution (fail-loud contract, cf.
  `claude_pools.py`) and is caught earlier by the T4 pin test; no user-waiting surface changes.
- [x] GROUND-TRUTH: PASS — ledger filled (all in-repo, each with file:line); internal facts read
  at Plan time: `_common`/`_read_brain` (`claude_process_manager.py:117-201`), `ai_root`
  (`config.py:130`), OUTPUT-LANGUAGE seam (`brain_dialog.py:303-304`), marker constants
  (`brain_dialog.py:56-69`), pin tests (`test_brain_dialog.py:703-740`,
  `test_normalizer_brain.py:115-147`, `test_lab_providers.py:122-129`), corpus locks
  (`test_brain_corpus_integrity.py:37-126`), e2e QA exclusion (`e2e_harness.py:64`), baseline
  (`runs/SUMMARY-compare.md`). No deferrals.
- [x] CROSS-REFS: PASS — final numbering grepped: `Task N` references appear only in the task
  graph/coverage map and point at existing Tasks 1–6; Clarify #1/#2 referenced from T3/T4 exist;
  no §-pointer targets a section this plan does not contain (design §-refs are to the design doc
  by name).
- [x] RED-FIXTURES: PASS — the single claimed-red fixture (T4 pin test) was proven red by a live
  probe at Plan time: `QAProvider().process_manager(get_settings(), MagicMock())._common == ()`
  and the Latin needle absent from `_system_prompt`. Brain tasks claim no red fixtures (belt is
  outcome-level; existing suites stay green).
- [x] PATH-PIN: PASS — every cited path verified to exist at Plan time (`ai/**` brain files,
  `apps/qa/providers/qa_provider.py`, `libs/llm/engine/{claude_process_manager,normalizer_surface}.py`,
  `libs/flows/brain_dialog.py`, the four test files, `others/acceptance/{METHOD.md,README.md}`,
  `sweep/{probes,checks,checks_selftest,token_weight}.py`, `runs/after/`,
  `docs/system/libs/llm/engine/surfaces.md`, `docs/development/process-observations.md`);
  created-by-task: `tests/apps/qa/providers/test_qa_provider_common.py` (T4), `runs/pack/` +
  `runs/SUMMARY-pack-compare.md` (T5).
- [x] BLAST-GREP: PASS — the DI change adds NO container dependency (kwarg inside an existing
  ctor call; provider method signature unchanged); construction sites enumerated:
  `apps/qa/providers/qa_provider.py` (the change), `tests/apps/qa/providers/test_qa_provider_{brain,model}.py`
  (construction-compatible), e2e harness EXCLUDES QAProvider (`e2e_harness.py:64` + mock at
  :147-151). No hardcoded counts invalidated (zero migrations; `applied == 36` untouched); no
  ban-/scope-list touched (`_INTENTIONALLY_UNWIRED` lists only `purchase-control.md`, which stays
  unwired); the new include site self-registers in `_wired_fragments()` (scans
  `apps/**/providers/*.py`).
- [x] REUSE-CATALOG: PASS — probe re-run at Plan (2026-07-13, query «qa provider common brain
  fragment include uzbek latin…»): no functional twin to build; nearest = the four existing
  `common=` provider sites (mirrored) + the equality-pin test pattern
  (`test_lab_providers.py:122` — reused). Design's 2026-07-12 re-probe cited for the phase's
  wider context; no new component is created, so no card is added.
