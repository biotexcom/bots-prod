# Hand-off — docs/ + process-rules restructure (repo phase 3)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: docs/ + process-rules".
**Design:** `docs/development/plans/2026-06-29-docs-process-rules-design.md` (full per-file content §4).
**Plan:** `docs/development/plans/2026-06-29-docs-process-rules.md` (8-task TDD step-plan).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-docs-process-rules-design.md` · commit `9cf98f19`
- [x] **Plan** — `docs/development/plans/2026-06-29-docs-process-rules.md` · commit `744af974`
- [x] **Execute** — tasks T1–T8 on `master` · commits `b0c1aab1` (T1 move) · `b6bae11d` (T2 skills) · `2d5ddce7` (T3 backlog) · `075242a5` (T4 ATOMIC swap) · `584ad985` (T5 re-point) · `329a7777` (T6 /audit tooling) · this hand-off update (T8)
- [ ] **Post-work** — `dev-post-work`: 0 verify → 1 `/lint` → 2 conditional gates → 3 `/test-quality` → 4 `/audit` → 5 `/pr-review-toolkit:review-pr` → 6 final verify → 7 `/commit` → 8 close phase

## WHAT this phase is
Pure docs/governance refactor (one tooling exception: `/audit` got `pip-audit` + `gitleaks`). DONE in Execute: (1) moved PROCESS artifacts into `docs/development/` (`plans/` + `handoff/` + new `backlog.md`); (2) authored the 5 `.claude/skills/dev-*` stage skills; (3) dissolved `development-plan.md` → thin `CLAUDE.md` + `.claude/rules/process.md` route (tiered loading); (4) `.claude/rules/*` is now fully read-only (backlog moved out).

## LOCKED decisions
- **3 buckets:** EAGER RULES = thin `CLAUDE.md` + `process.md` route + unchanged domain rules. SKILLS = `dev-{design,plan,execute,post-work,hand-off}`. DATA = `docs/development/{backlog.md,plans/,handoff/}`.
- `dev-hand-off` is a helper skill (not a 5th stage), referenced by the 4 stage skills (DRY).
- `development-plan.md` DISSOLVED; `backlog.md` = one FILE.
- **DEFERRED (NOT this phase):** spec-sync / English-skills / RU/UZ / drift-lock rules → a FUTURE `.claude/rules/specs.md`. They STAY verbatim in `CLAUDE.md` `## Spec sync` now.

## SCOPE of next step (Post-work)
Run `dev-post-work` (clean session, strict sequential, each step BLOCKING). This phase touched **almost no code**, so most code gates are "not triggered" — state that, don't skip silently:
- **0 verify-gate** — `pytest tests/` (full). Execute already proved `tests/call_bot tests/libs tests/potential` green = 4814 passed, 1 pre-existing xfail. Run full once more.
- **1 `/lint`** — only TWO `.py` files changed, both COMMENT-only edits in `tests/` (`test_card_actions_after_save.py`, `test_docs_system_structure.py`). No production `.py` changed. Expect clean.
- **2 conditional gates** — NONE triggered (no migrations/repo/SQL, no `bot.*`/aiogram, no feature flow, no hot path). State so.
- **3 `/test-quality`** — no business logic changed → nothing to mutate; state so.
- **4 `/audit`** — now includes the NEW `pip-audit` + `gitleaks` steps added THIS phase. See GOTCHAS for the pre-existing findings (advisory CVEs + 3 historical secrets) — none introduced by this change; branch scan `main..HEAD` is clean.
- **5 `/pr-review-toolkit:review-pr`** — subagents on the `main..HEAD` diff (mostly markdown + the move). If subagents unavailable → SKIP + report (never single-context self-review).
- **6 final verify** + **7 `/commit`** (post-work fixes only; if nothing changed → no-op).
- **8 close phase** — DELETE this hand-off + the plan (`2026-06-29-docs-process-rules.md`) + the design (`...-design.md` — this is its ONLY phase) + the backlog row; run the orphan sweep; seed NO next phase (the other infra/medtrack phases already have their own hand-offs). NO deploy.

## READ-FIRST (Post-work session)
1. `.claude/rules/process.md` + `dev-post-work` skill — the post-work chain you execute.
2. This hand-off's GOTCHAS — the pre-existing findings `/audit` will surface (so you don't mistake them for regressions).
3. `git diff main..HEAD --stat` — see the full phase footprint (move + skills + process.md + thin CLAUDE.md + backlog + audit tooling).

## GOTCHAS / findings (Execute-verified — READ before Post-work)
- **SECURITY — owner action (NOT a per-change blocker).** The new `gitleaks` full-history scan (2752 commits) surfaced **3 pre-existing secrets in git history**: a Unitalk History-API key in an OLD version of `docs/call/system/sip-cause-codes.md` (today's line 18 is harmless), a `generic-api-key` in `unitalk_recorder/install.sh` (not in the current tree), + 1 more. Links point at the `bots-prod` GitHub history. **Recommend: rotate those keys + decide on history rewrite.** The `/audit` gitleaks step is deliberately scoped to `gitleaks git --log-opts="main..HEAD"` (secrets the CHANGE adds) — that branch scan is CLEAN — so it does NOT permanently block on these historical findings.
- **`.env` secrets are expected** — a `gitleaks --no-git` working-tree scan flags `.env` (CHAKRA tokens etc.), but `.env` is gitignored / never committed → not a leak. The audit gate (git mode) ignores it.
- **pip-audit advisory CVEs (pre-existing):** `starlette 0.52.1` → PYSEC-2026-248/249 + CVE-2026-48817/48818. Advisory; not introduced here; owner/separate dependency-bump decision.
- **CROSS-PHASE — ai-brain-bundles (RESOLVED 2026-06-29 by owner).** That phase's design §2 had planned to DELETE the CLAUDE.md spec blocks (§37/39/40). Owner REVERSED that: the spec blocks are KEPT (now under thin `CLAUDE.md` `## Spec sync`, deferred to a future `specs.md`). The ai-brain-bundles design + hand-off were updated this phase to "KEEP — do NOT delete"; the ONLY allowed CLAUDE.md touch there is updating the ASSISTANT-DELIVERY block's mechanics wording (it names `setup_qa_assistant.sh`, which that phase deletes) to the `ai/` loader. Its + apps-move's "NEW process NOT live yet" GOTCHAs were also updated (the process IS live now).
- **3 unrelated modified files kept OUT of every phase commit** (deliberate): `docs/potential/llm-normalization.md`, `docs/qa/system/claude-code-errors-and-compaction.md`, `libs/templates/claude_banners.py` were already modified-uncommitted at session start. Used targeted `git add` (never `git add -A`) so they stayed untouched. They remain unstaged — owner decides their fate (NOT this phase).
- **Spec-pointer fix (owner-approved live):** the SPEC SYNC block's dangling "Details + per-step duties in `.claude/rules/development-plan.md`." was REMOVED (owner said «убирай») — the duties are already in the next sentence; nothing lost; acceptance clean.
- **Acceptance grep filter:** the design/plan greps anchor `^\./` but this `grep -rn` emits paths WITHOUT `./` — use `grep -vE '(^\./|^)(docs/development/|webapp/)'`. Re-verified: 0 stale refs outside `docs/development/` + `webapp/`.
- **`webapp/` OUT OF SCOPE** — separate domain; its `docs/plans/` citations are webapp's own concern; do NOT touch, do NOT ask.

## NEXT
**Post-work** — invoke `dev-post-work`; run steps 0→8 in order, each BLOCKING. Most code gates report "not triggered" (docs-only). At step 8, DELETE this hand-off + the plan + the design + the backlog row + orphan-sweep; NO next-phase seed; NO deploy. Then `/clear`.

## OUT of scope
`.claude/rules/specs.md` (spec rules — future design) · brain specs → `ai/skills/` (ai phase) · product/system specs · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · the 3 unrelated uncommitted files · remediating the historical secrets / dependency CVEs (owner-driven) · any code/behaviour change.
