# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) and потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax).
- Dependencies via `uv`.
- `.env` mirrors prod. `.env.test` for local dev (`ENV=test`).

## Claude budget — bot surfaces (since 2026-06-15)
The bot's Claude features (`claude -p` / Agent SDK — potential normalizer + QA assistant) bill from a SEPARATE monthly credit: **$200/mo on Max 20x, at standard API rates** — NOT the subscription's weekly limit (interactive Claude Code / chat stays on the weekly limit; buckets don't commingle). Exhausting the credit stops the bot's Claude features until the monthly refresh (managers see the «Лимит запросов» banner; bot keeps running). Any change that raises per-question token draw (resume/full-history memory, model upgrades, longer prompts) spends this pool — check the "Agent SDK" line in subscription Usage after such changes (first check: 2026-06-16, take 1-day draw ×30). Levers if burning fast: lean memory (no resume), extra-usage top-up, cap history length.

## Development cycle — MANDATORY
Each step runs in a FRESH session. At the end of every step, write the hand-off into `docs/HANDOFF.md` (see §"Hand-off file — MANDATORY") and commit it; the user runs `/clear` and the next session reads `docs/HANDOFF.md` to continue.

1. **Design** — `superpowers:brainstorming`. Decide approach, write `docs/plans/YYYY-MM-DD-<feature>-design.md`. → handoff → `/clear`.
2. **Plan** — read `CLAUDE.md`, `.claude/rules/development-plan.md`, the design, and every relevant global skill IN MAIN CONTEXT (subagents forbidden — they summarize). Then `superpowers:writing-plans` → `docs/plans/YYYY-MM-DD-<feature>.md` with TDD steps. → handoff → `/clear`.
3. **Execute** — `superpowers:executing-plans`. Task by task in main context. → handoff → `/clear`.
4. **Post-work** — clean session, strict order, no parallel:
   `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
   Subagents are allowed ONLY in `/pr-review-toolkit:review-pr`. If subagents are unavailable, SKIP that step and report — do NOT fall back to a single-context review.

## Hand-off file — MANDATORY
The cross-session hand-off lives in ONE permanent file, `docs/HANDOFF.md` (never in chat). It holds a small cursor for each phase in flight (normally exactly one): a link to the phase's backlog row, a link to the design/plan docs that hold ALL nuances, a 4-stage checklist (Design / Plan / Execute / Post-work — tick each with its commit hash), and a `NEXT:` line stating the exact next action. It stores NO detail itself — only links; nuances live in `docs/plans/<feature>-design.md` / `<feature>.md`. The FILE is permanent; only a phase's SECTION is created and deleted.
Action rules — follow exactly:
- **Start of every `/clear`'d session:** read `docs/HANDOFF.md` FIRST. Find the phase's section, read `NEXT:`, open the linked detail doc, then act.
- **Create a section** when you START a phase — at the end of its Design step, or when you pick up a phase whose design already exists. Tick only the stages already done; set `NEXT:` to the first undone stage. You do NOT need all four stages to create it.
- **End of EVERY cycle step:** update the section (tick the finished stage + its commit hash, rewrite `NEXT:`) and COMMIT `docs/HANDOFF.md`. Design also ADDS the phase's backlog row to `development-plan.md`; Plan ticks Plan; Execute ticks Execute; Post-work ticks Post-work, then DELETE the section AND the backlog row — unless a continuation phase starts here, in which case rewrite the section for that phase.
- **Only the session that did the work writes its hand-off.** A fresh session reads and continues; it ticks/extends the section only after IT finishes a step. Never fabricate a hand-off without context.
- **Switching phases:** finish the current phase through Post-work first. Switch earlier ONLY if pausing breaks nothing (e.g. a multi-phase feature whose earlier phases are closed and later ones are independent / not yet due); then keep the phase's section with its progress + a `NEXT:` that says exactly how to resume. If abandoning would break something, you may NOT switch.
- **Deleting a section loses nothing** — git history + the permanent design/plan docs are the archive.

`docs/HANDOFF.md` is under `docs/` (not a rules file) and is freely editable as the cycle requires. **These hand-off edits and their commits are pre-authorized by THIS rule — every session creates / updates / commits `docs/HANDOFF.md` and the backlog row AUTOMATICALLY at each step, and does NOT ask the user for permission** (this overrides the default "commit only when asked" for these two files). Cross-references: `docs/HANDOFF.md` ↔ `CLAUDE.md` ↔ `.claude/rules/development-plan.md`.

## Phase rules — MANDATORY
- **EDITING RULES AND `CLAUDE.md` IS FORBIDDEN**: YOU **MUST NOT** EDIT `CLAUDE.md`, `.claude/rules/*.md`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. **NO EXCEPTIONS.** The ONLY allowed touches on `.claude/rules/development-plan.md` are the hand-off-cycle backlog edits — add/update a phase's row through the cycle and delete it at Post-work completion (per §"Hand-off file — MANDATORY" + §"Phase completion") — nothing else. `docs/HANDOFF.md` is under `docs/` (NOT a rules file) and is freely editable as the cycle requires.
- **SPEC SYNC — MANDATORY (TWO synced specs per feature)**: every feature owns a PAIR — `docs/<project>/<feature>.md` (**MANAGER spec**: 100% behaviour + EVERY outcome for a non-technical reader, RU/UZ, STRICT-RULE banner + screen mock-ups, NO code/variable names/DB columns — **this manager spec IS the in-bot assistant's Skill: one self-contained `SKILL.md` (≤500 lines, no bundled sub-files, so the read-only assistant needs no `Read`), with YAML frontmatter carrying a `description` of when the spec is relevant**) and `docs/<project>/system/<feature>.md` (**SYSTEM spec**: living technical reference — screens↔files, data, flows, invariants, every branch). **`system/` is MANDATORY; ALL technical detail lives there ONLY; the flat level is clean prose ONLY** — the assistant's Skills are generated from `docs/<project>/*.md` only (non-recursive), never `system/`. Details + per-step duties in `.claude/rules/development-plan.md`.
- Both specs are DRAFTED in the Design doc, RE-REVIEWED in the Plan ("what result did we miss?"), and FINALIZED as the FINAL task of Execute to match shipped code 100%. One file = one feature (new feature → new pair, don't bloat an existing file). Spec sync touches `docs/<project>/` exclusively — NEVER `CLAUDE.md`/`.claude/rules/*.md`. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`.
- **ENGLISH SKILLS + RU/UZ STRINGS TABLE — MANDATORY**: a MANAGER skill is written ENTIRELY in English — the explanation prose AND the screen mock-ups (English placeholders; sample names transliterated; dates in English form, e.g. `🌙 25 May · in 5 days`). On-screen labels are referenced in prose by emoji + an English word (`🟢 Started`, `🤒 Treatment`). **EVERY Russian/Uzbek on-screen string lives ONLY in a per-skill reference table** — a `## All strings (RU / UZ)` section (grouped: buttons / popups / prompts / card-line formats) PLUS any `| State | RU | UZ |` format tables — with the **Uzbek taken VERBATIM from the code that renders it** (`_t(ru=…, uz=…)` in the feature's `templates/*.py`, plus `weekday.py` / `relative_date.py` for dates), NEVER invented or machine-translated. **ONE STRING = ONE TABLE per skill**: a string lives EITHER in "All strings" OR in a sole-source `| State | RU | UZ |` format table — NEVER in both; condition/logic tables (button colours, popup triggers, dispatch) reference a string by emoji + its English meaning (the "age is normal" popup → §"All strings"), never by an RU/UZ copy — duplicated copies are the prime drift source (8 real spec↔code drifts found 2026-06-10, ALL sat in duplicates while the canonical tables were correct). Before writing, grep the feature's `_t(ru=…, uz=…)` to build the table; sourcing from code DOUBLES as a drift audit (caught real bugs: wrong LABEL `🟢 Пришла`→`🟢 Сдала`, wrong UZ `Oylik`→`Hayz`, `Koki`→`Koklar`, `Mos kelmaydi`→`Mos emas`). **NO Russian anywhere outside those RU/UZ tables** — not in prose, not in mock-ups; the ONLY Cyrillic allowed outside the tables is a code-literal label identical in both languages (e.g. `ИМТ`). Emoji-only buttons (`[🆕]`, `[🌙💊]`, `[1][2][3]`) and sample data (names, cities) carry no language. **WHY:** the manager never reads the skill — the in-bot assistant reads it and answers in the manager's language by pulling the RU **or** UZ form from the table; an all-English skeleton means a Russian word can never leak into an Uzbek answer (the assistant's own `docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md` carries the matching runtime rule: reply in the manager's language, take labels from "All strings", mock-ups are dev-reference only). **ENFORCED by drift-lock tests** (`tests/libs/docs/`): Cyrillic outside the RU/UZ tables (loose pair lines allowed only inside "All strings"), a missing STRICT-RULE banner, or a body-table string duplicated inside "All strings" each FAIL the suite — so the style cannot silently regress. Coverage: `docs/potential/` + `docs/call/` (locks parametrize over `SKILL_PROJECTS` in `tests/libs/docs/test_manager_skills_english_only.py`) — when another project's specs adopt this style, ADD it to that tuple in the same phase. This SUPERSEDES the former rule (RU mock-ups + a `Text buttons (RU / UZ)` line under each fence + "pair every string ≥ once inline").
- **ASSISTANT DELIVERY = Skills, not rules**: the in-bot assistant receives ONLY the flat manager specs, delivered as Claude Code Skills. `setup_qa_assistant.sh` copies each `docs/<project>/<feature>.md` → `qa-assistant/.claude/skills/<project>-<feature>/SKILL.md` (one file = one skill; folder name `<project>-<feature>` avoids cross-project name collisions) plus a `specs-index` skill (table of contents). `docs/<project>/system/**` is NEVER copied — the assistant never sees technical specs. The generator is GENERIC (loops over a project list; adding a project = one line) and idempotent. `qa-assistant/.claude/settings.json` keeps `deny:[Edit,Write,Bash,NotebookEdit,Read]` and adds `allow:["Skill"]`. Progressive disclosure: only skill descriptions load at session start; a spec body loads only when its topic is asked.
- **PHASE COMPLETION — MANDATORY**: WHEN A PHASE IS DONE, YOU **MUST** DELETE ITS ROW FROM THE BACKLOG TABLE IN `.claude/rules/development-plan.md` AND DELETE ITS SECTION FROM `docs/HANDOFF.md` (per §"Hand-off file — MANDATORY"). NO EXCEPTIONS. The backlog tracks ONLY pending work — completed phases live in `git log` + `docs/plans/`. Skipping this step is FORBIDDEN.
- **READ BEFORE EVERY STEP — MANDATORY**: BEFORE STARTING ANY STEP (Design / Plan / Execute / Post-work), YOU **MUST** FULLY READ `.claude/rules/development-plan.md` END TO END AND FOLLOW IT EXACTLY. NO SKIMMING. NO ASSUMPTIONS FROM PRIOR SESSIONS.

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the project's slash commands. Fix every finding. No deploy without a clean audit.

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` skill BEFORE designing layer boundaries, module placement, or new services.
- **Design patterns** — read `python-design-patterns` BEFORE introducing new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE writing perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE writing SQL or query code.
- **Async** — parallelize via `asyncio.gather` / `TaskGroup`. Heavy work in background via `fire_and_forget_*`. Trainee MUST NOT wait more than 500ms for any UI response.
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, and code comments.
- **Structured logging** — every new or changed code path MUST emit `structlog` events. No logs = code rejected. Full rules in `.claude/rules/logging.md`: per-project `module` tag, full (untruncated) logs, manager attribution, 100% behavioural capture at INFO (every input/reply/button), no silent bot failure, dev=console / prod=JSON + log rotation. 100% behavioural capture is guaranteed by a CENTRAL `BehaviourLogMiddleware` (buttons/messages/popups) + manager AND contact attribution (`manager_id` + `contact_id` from the opened-card session) in contextvars; handlers emit only business events; enforced by a drift-lock test.
- **Monorepo boundaries** — direct imports between feature projects (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) are FORBIDDEN. Code used by 2+ projects MUST move to `libs/`. A cross-project import is a rejected change — drift-lock test greps for it.
- **DRY / no duplication** — duplicated logic is extracted into a shared function/module: within a project → a common file (`common/`); across projects → `libs/`. Rule of three (extract on the third copy). Copy-pasted logic is a rejected change.
- **Architecture up front** — every new design MUST pick scalable architecture/patterns from the start (read `python-layered-architecture` + `python-design-patterns`) for the known growth path, so code is not rewritten later. No speculative abstraction (YAGNI). Project stack is LOCKED: modular monolith, layered modules (handlers→services→repositories via Dishka), in-process calls — NO microservices / message broker / CQRS without explicit sign-off. The pattern catalogue lives in the skill, not here.

## Git workflow
- `master` — dev branch. All work happens here.
- `main` — prod branch. Deploy via `git merge master` → push.
- Direct commits to `main` are forbidden.
- Rollback via `git revert` or `git reset` by hash.
- No feature branches.

## Reference paths
- Phase backlog: `.claude/rules/development-plan.md`
- Per-phase design + plan: `docs/plans/`
- Business specs: `docs/call/`, `docs/potential/`, `docs/visa/`, `docs/webapp/`
- Logging rules: `.claude/rules/logging.md`
- Project rules (auto-loaded every session): `.claude/rules/*.md`

## Markdown style
No blank lines between bullet items. One blank line before tables and headings only. Every blank line wastes context.
