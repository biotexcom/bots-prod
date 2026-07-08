# Process observations — accumulator

Append-only log of dev-PROCESS friction and improvement ideas (rules, skills, commands, docs, cycle
mechanics — NOT product bugs). Written AT THE MOMENT a trigger fires — never from memory at session
end. Consumed by `/process-retro` (weekly or on accumulation). The pointer rule lives in `CLAUDE.md`
«Propose improvements»; entries are PROPOSAL fuel only — the noticing session never acts on them.

**How to write:** the moment a trigger fires, append ONE table row at the END of this file —
`## Log` is deliberately the LAST section, so a blind append always lands in the right place.
Keep cells TERSE (≤2 short sentences; details live in git/the commit). Row shape:
`| <status> | YYYY-MM-DD | <phase/context> | <trigger> | <what happened → fix idea> | <resolution or —> |`

**Status (first column — grep `'^| ⏳'` shows everything open):**
- ⏳ open — waits for the next retro
- 📌 parked — single occurrence, survives retros with a `seen:N` counter until a pattern forms
- ✅ applied — fixed with the owner's go (name who/when + commit in Resolution)
- 🚫 declined — owner decided not to act (record it so retros never re-propose)
- ➡️ folded — moved into a phase's scope/plan (name which)

**Triggers (write when ANY of these happens):**
- **rule-unclear** — re-read a rule/skill twice because its wording is ambiguous
- **rule-gap** — did something no rule covers (had to invent an approach)
- **rule-conflict** — two rules contradict each other, or a rule contradicts the code
- **gate-friction** — a hook/gate blocked legitimate work or needed a workaround
- **third-repeat** — writing the same boilerplate a 3rd time (extraction / component-catalog candidate)
- **plan-blindspot** — a test/check failed where the plan predicted nothing
- **owner-correction** — the owner corrected the session (ALWAYS an entry, no exceptions)
- **doc-miss** — searched the codebase >2 min for something a doc/spec should have stated
- **out-of-scope-idea** — saw a better approach outside the current scope (record INSTEAD of doing)

An honest zero is allowed — a substantial session with zero entries states that in its hand-off
(silence is not allowed).

## Retro history
(each `/process-retro` run appends: date · entries consumed · patterns found · proposals
accepted/rejected · applied-changes-verification results. Keep each entry ≤4 lines — details are
in the applied commits; reports are deleted per lifecycle.)
- 2026-07-04 · UNATTENDED weekly run #1 · consumed 0 accumulator entries (file created same day;
  window = hand-off ⚠️-blocks + git log since 2026-06-27 + claude-mem) · 6 patterns → owner
  accepted 6/6, applied same day (commit `09fee681`): P1 stale xdist_group purged · P2 PATH-PIN +
  BLAST-GREP plan gates (hook, 8 gates) · P3a add&&commit bypass blocked · P3b archive plan
  renamed `-archive.md` + hook-exempt · P4 already fixed by `4b2065cb` · P5 citation-sweep
  enforced in dev-ledger-gate · P6 «applied-sync» exception in CLAUDE.md · verify next run:
  P1 grep xdist_group empty; P2/P3a/P5 hooks fire on real commits; P6 registry rows ship same-change.

## Log

| St | Date | Context | Trigger | Observation → idea | Resolution |
|---|---|---|---|---|---|
| 📌 | 2026-07-04 | retro | rule-conflict | Hand-offs `cost-tracking.md` + `infra-ch-migration-vpn.md` are Russian vs the English-only artifact mandate → translate on each phase's next touch | seen:1 |
| 📌 | 2026-07-04 | retro-apply | gate-friction | `require-selfverify.sh` bypass guard matches «git add … git commit» INSIDE string literals (fired on an echo payload) → match command-initial positions / strip quoted segments | seen:1 |
| ✅ | 2026-07-04 | 1c Execute | rule-conflict | dev-execute §6 orders `tighten-types`/`try-except` skills, but both set `disable-model-invocation: true` — the model cannot invoke what §6 mandates (corrected 2026-07-04: skills EXIST; the flag is the blocker) → flip the flag on both or reword §6 | RESOLVED owner-authorized 2026-07-08 (fix-2b Execute session; recurred at its self-audit): flag REMOVED from both `~/.claude/skills/{tighten-types,try-except}/SKILL.md` (dir gitignored in ~/.claude — no commit exists); both now model-invocable, §6 works as written — same fix as pre-mortem |
| ⏳ | 2026-07-04 | 1c Execute | plan-blindspot | Migration DDL FK'ing a table from ANOTHER namespace crashes fresh-DB apply (call_bot/018 → conduit; C-Exec-1) → dev-plan gate: cross-namespace FK requires apply-order proof | — |
| ⏳ | 2026-07-04 | 1c Execute | rule-conflict | Plan added `producer_dialog.py` to the no-fsm-read ban-list while itself mandating FSM scratch there (C-Exec-2) → plan self-verify: cross-check ban-list additions vs the file's own spec | — |
| ⏳ | 2026-07-04 | 1c Execute | gate-friction | `git add -A` unsafe with the owner's parallel session (foreign staged rename rode into `e742448c`) → mandate pathspec-scoped staging+commits in dev-plan/dev-execute | — |
| ⏳ | 2026-07-04 | 1c Execute | plan-blindspot | Plan fact marked "verified" was wrong (`data_key="trainee"`, not `"manager"`), caught only at E2E → "verified" plan facts must carry the file:line they were read from | — |
| ➡️ | 2026-07-04 | 1c post-Execute | rule-gap | Owner Q&A surfaced 2 seatbelt gaps the 34-agent review missed (write-tools callable pre-✅; outcome check = presence, not content) → review lens: for every brain-rule invariant ask "where is the SAME rule in code?" | folded into 1г scope (owner-directed 2026-07-04) |
| 🚫 | 2026-07-04 | 1c Post-work | gate-gap | Execute's final "ruff clean" claim false at Post-work entry (27 errors, 24 unformatted; review-fix pass landed unlinted) → idea: end-of-Execute lint over the phase diff | DECLINED by owner 2026-07-04 — Post-work lints anyway, no double gate |
| ✅ | 2026-07-04 | 1c Post-work | test-blindspot | Donor-age tests + the tools' age gate ran on the REAL clock (testing.md #16 violated silently) → drift-lock flagging `business_today`-dependent code whose tests never freeze | APPLIED owner-authorized 2026-07-04: `tests/libs/core/test_clock_freeze_drift.py` (ratchet, 13 legacy allowlisted shrink-only) |
| ➡️ | 2026-07-05 | 1d Plan | spec-stale | `docs/system/apps/lab/general-board.md` still documents the `.env` `LAB__` registry although 1c moved lab identity to `lab_partners` (mig 019) → knowledge-sync should grep the OLD mechanism's name across docs/system | folded into 1d Plan Task 25 |
| ✅ | 2026-07-05 | owner Q&A | rule-conflict | middleware.md §5 said denied CallbackQuery → `show_alert=True`, but ManagerAccessMiddleware + TopicGroupGuard both toast (`False`) → align rule or code | RESOLVED same day: owner chose TOAST always; rule aligned to code (`171ecc63`); acceptance Блок S pins it |
| ⏳ | 2026-07-05 | 1d Execute | gate-friction | `uv run pytest … \| tail` masked pytest's exit code — a `&&` chain committed a broken state (Task 9, fixed forward `bb03c631`) → dev-execute: check exit codes explicitly, never through a pipe | — |
| ⏳ | 2026-07-05 | owner session | out-of-scope-idea | Per-skill scoreboard kept ONLY by the retro in a non-loaded file (skill · runs · last change · did-it-help). Run-notes must NEVER go into skills — always-loaded = bloat. | — |
| ⏳ | 2026-07-05 | owner session | out-of-scope-idea | Rules diet: `.claude/rules/*` auto-load whole every session → move encyclopedic feature sections (e.g. handlers.md §27–40) to on-demand homes, invariants stay. Cut by transcript evidence, not taste. | — |
| ⏳ | 2026-07-05 | owner session | out-of-scope-idea | Add a token metric to each Retro history line (median tokens per stage this window, from claude-mem/ledger data) — makes «eats less, delivers better» a measurable trend instead of a feeling | — |
| ⏳ | 2026-07-05 | 1g Post-work | gate-scope | Post-work `/lint` "mypy on changed files" red on 10 changed TEST files (82 strict errors), but `tests/` is NOT a maintained mypy surface — 8 UNTOUCHED test files already fail at base; the real gate is prod (`apps/`+`libs/`). Ambiguous scope forced a judgement call → make `/lint`/dev-post-work explicit that mypy gates prod only, OR add a `[[tool.mypy.overrides]]` for `tests.*`, OR a scoped test-mypy gate. | — |
| ⏳ | 2026-07-05 | 1g Post-work | test-blindspot | `/mock-sync` parity rests on per-method tests with NO single grep-based drift-lock (testing.md «Mock parity» prefers one); a new served `bot.*` could silently go unrouted → add a drift-lock greping prod `bot.<method>` calls + registered update-types against the mock router. | — |
| ⏳ | 2026-07-06 | fix-1 Plan | rule-stale | testing.md §1 canonical fast-subset command (`pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/`) predates `tests/apps/lab/` — a lab-only change run "per the rule" skips the entire lab suite; every lab plan/execute must remember to add it manually → widen the canonical trio or state the per-project rule | — |
| ⏳ | 2026-07-07 | fix-2 Plan | rule-conflict | dev-plan §5 invokes plugin skill `superpowers:writing-plans` whose own instructions contradict the project cycle (save path `docs/superpowers/plans/`, header pointing at superpowers executors, end-of-plan "which execution approach?" question vs `feedback_plan_stage_no_questions`) — planner must mentally override 3 points every time → dev-plan could state explicitly which parts of that skill are authoritative (task structure/TDD steps) and which are overridden (path, header, execution hand-off) | — |
| ⏳ | 2026-07-08 | fix-2a Post-work | rule-gap | error-handling.md enumerates no canonical aiogram TRANSIENT set — this phase shipped the same too-narrow degradation catch TWICE (`_post_anchor` + `_maybe_eager_topic` caught BadRequest/Forbidden but let `TelegramNetworkError`/`TelegramServerError` escape; one was pack-loss CRITICAL, both found only at the review fan-out) → add one rule line: a "degrade, never fail" catch MUST include `TelegramNetworkError` + `TelegramServerError` (+ RetryAfter where no GroupSender absorbs it), cf. `edfba072` | — |
| ✅ | 2026-07-08 | fix-2b Design | rule-conflict | dev-design §8 mandates "Invoke `pre-mortem`", but that skill shipped `disable-model-invocation: true` — the Skill tool refused it every Design session (error hit this session); workaround was reading its SKILL.md by path and applying the method manually | owner-authorized 2026-07-08 (variant Б): flag REMOVED from `~/.claude/skills/pre-mortem/SKILL.md` (dir gitignored in ~/.claude — no commit exists); skill now model-invocable, dev-design §8 works as written |
| ⏳ | 2026-07-08 | fix-2b Execute | plan-gap | `tests/libs/test_migrate_fresh_db.py:77` hardcodes the TOTAL migration count (`assert applied == 34`); the plan added 2 migrations and its BLAST-GREP enumerated every touch point but missed this drift-lock → red only at the mandatory full suite (fixed `36`). Any migration-adding plan hits it → dev-plan BLAST-GREP should grep hardcoded counts/inventories (`applied ==`, `count(*) ==`), not just symbol names | — |
| ⏳ | 2026-07-08 | dry/edit-rights concepts (session «two») | plan-blindspot | Manual «refuter before Design» pass on 2 concept docs (fresh same-model session, blind authorship, evidence-obligation, refute framing) yielded 20 findings incl. 3 BLOCKER + 6 false «verified» facts the authoring session missed → candidate: standing dev-design step (battle-tested brief in session «two»; refuters err too — 1 refuter claim was itself disproven — owner/session triage stays mandatory) | — |
| ⏳ | 2026-07-08 | dry/edit-rights concepts (session «two») | rule-gap | Research subagents recorded 6 false/distorted facts as «verified» (nonexistent principle attributed to arxiv 2603.16586; Cursor flow inverted; «1–2%» vs measured 17–83%) → candidate rule for dev-design/dev-plan: KEY facts from agent reports get a second independent verification before being written into a doc | — |
| ✅ | 2026-07-08 | fix-2b Post-work | doc-rot | The libs-reorg (`libs/services/*` → `libs/llm/engine/*`, `libs/core/*`, `libs/topics/*`) left ~20 rotted module citations across the log-event registries (`docs/system/libs/middleware/dispatcher/logging-events.md`, `docs/system/apps/potential/logging-events.md`, `docs/system/apps/call/log-module-tag.md`) AND in owner-governed `.claude/rules/logging.md` §1 (`libs/logging_config.py::_add_module` → actually `libs/core/logging_config.py`). Same failure mode as the DI §15 / 1a-design rot (retro P5). Repointed the docs/system ones; owner authorized the rule line 2026-07-08 → `.claude/rules/logging.md` §1 + `2026-07-06-owner-console-design.md` fixed too | ✅ RESOLVED 2026-07-08 (owner-authorized): all 4 surfaces repointed; open item = a MOVE/rename phase must grep the old dotted path + old file path across `docs/ .claude/ ai/`, not just the code |
| ⏳ | 2026-07-08 | fix-2b Post-work | gate-gap | The Execute stage's per-task ruff pass ran `ruff check` but never `ruff format`; Post-work `/lint` found 6 of the phase's files unformatted (`ruff format --check` red). `check` and `format` are different commands → dev-execute's per-task lint step should state BOTH, or the hook should run `ruff format --check` | — |
| ⏳ | 2026-07-08 | fix-2b Post-work | gate-hazard | Post-work Step 5 runs 6 reviewer subagents in parallel on the WORKING TREE. Two of them (`pr-test-analyzer`, and my own mutation checks) MUTATE prod files to verify a finding kills a mutant, while `code-reviewer` reads the same files — it filed a "tool output does not match disk / something is rewriting files" alarm and nearly reported a phantom bug ("the §4.1 Sonnet change is a silent no-op"). Nobody corrupted anything; it is a read/write race between concurrent reviewers. Cost: one reviewer spent its budget on the false trail. → dev-post-work §5 should either tell mutation-verifying agents to work in a `git worktree` (`isolation: "worktree"`), or run read-only reviewers and mutation-verifiers in separate waves | — |
| ⏳ | 2026-07-08 | tooling-dry Design | rule-conflict | dev-design §8 mandates invoking the `pre-mortem` skill, but the global pre-mortem SKILL.md is production-code-scoped (fictional incident reports, AskUserQuestion, PRE-MORTEM.md output) — unusable verbatim in a doc-only Design phase → applied its fragility CATALOGUE as a checklist instead (yielded 3 real design fixes); candidate: a "design-doc mode" note in dev-design §8 or the skill | — |
| ⏳ | 2026-07-08 | fix-3 Plan | rule-gap | The fix-3 Design session ended WITHOUT its session-end mechanics: design doc left uncommitted (untracked), no hand-off created, backlog row still `NEXT: Design` — the Plan session had to reconstruct the stage from the doc's own self-review stamp and repair the artifacts (catch-up commit + hand-off). Nothing enforces the dev-design session-end block → candidate: a hook/gate that refuses `/clear`-time state where `docs/development/plans/*-design.md` is untracked, or a dev-design ledger line for the end-block | — |
| ⏳ | 2026-07-08 | fix-3 Execute | gate-friction | The ledger-gate hook (`require-selfverify.sh`) reads `$CLAUDE_PROJECT_DIR` (the MAIN worktree), not the session's actual cwd. During the owner-authorized `fix-3` worktree phase it BLOCKED combined `git add && git commit` because the concurrent fix-2 session had a dirty plan (`2026-07-08-tooling-dry.md`) in the main tree — a file this session never touched. Workaround: split into separate `git add` then `git commit` calls. → candidate: make the hook resolve the repo root from the invoking cwd (`git rev-parse --show-toplevel`) so a sibling worktree's dirty state can't block an unrelated commit | — |
