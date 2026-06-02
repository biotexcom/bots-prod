# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) and потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax).
- Dependencies via `uv`.
- `.env` mirrors prod. `.env.test` for local dev (`ENV=test`).

## Development cycle — MANDATORY
Each step runs in a FRESH session. At the end of every step, output a handoff message describing what to do next; the user runs `/clear`, starts a new session, and pastes the message to continue.

1. **Design** — `superpowers:brainstorming`. Decide approach, write `docs/plans/YYYY-MM-DD-<feature>-design.md`. → handoff → `/clear`.
2. **Plan** — read `CLAUDE.md`, `.claude/rules/development-plan.md`, the design, and every relevant global skill IN MAIN CONTEXT (subagents forbidden — they summarize). Then `superpowers:writing-plans` → `docs/plans/YYYY-MM-DD-<feature>.md` with TDD steps. → handoff → `/clear`.
3. **Execute** — `superpowers:executing-plans`. Task by task in main context. → handoff → `/clear`.
4. **Post-work** — clean session, strict order, no parallel:
   `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
   Subagents are allowed ONLY in `/pr-review-toolkit:review-pr`. If subagents are unavailable, SKIP that step and report — do NOT fall back to a single-context review.

Handoff message format:
```
Phase <feature> — continue with <next step>. Read:
- CLAUDE.md
- .claude/rules/development-plan.md
- docs/plans/YYYY-MM-DD-<feature>-design.md
- docs/plans/YYYY-MM-DD-<feature>.md (if it exists yet)

Done so far: <list>.
Next: <concrete next action>.
Watch out for: <gotchas>.
```

## Phase rules — MANDATORY
- **EDITING RULES AND `CLAUDE.md` IS FORBIDDEN**: YOU **MUST NOT** EDIT `CLAUDE.md`, `.claude/rules/*.md`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. **NO EXCEPTIONS.** The ONLY allowed touch on `.claude/rules/development-plan.md` is removing a finished phase's row at completion (per §"Phase completion") — nothing else.
- **SPEC SYNC — MANDATORY (TWO synced specs per feature)**: every feature owns a PAIR — `docs/<project>/<feature>.md` (**MANAGER spec**: 100% behaviour + EVERY outcome for a non-technical reader, RU/UZ, STRICT-RULE banner + screen mock-ups, NO code/variable names/DB columns — **this manager spec IS the in-bot assistant's Skill: one self-contained `SKILL.md` (≤500 lines, no bundled sub-files, so the read-only assistant needs no `Read`), with YAML frontmatter carrying a `description` of when the spec is relevant**) and `docs/<project>/system/<feature>.md` (**SYSTEM spec**: living technical reference — screens↔files, data, flows, invariants, every branch). **`system/` is MANDATORY; ALL technical detail lives there ONLY; the flat level is clean prose ONLY** — the assistant's Skills are generated from `docs/<project>/*.md` only (non-recursive), never `system/`. Details + per-step duties in `.claude/rules/development-plan.md`.
- Both specs are DRAFTED in the Design doc, RE-REVIEWED in the Plan ("what result did we miss?"), and FINALIZED as the FINAL task of Execute to match shipped code 100%. One file = one feature (new feature → new pair, don't bloat an existing file). Spec sync touches `docs/<project>/` exclusively — NEVER `CLAUDE.md`/`.claude/rules/*.md`. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`.
- **BILINGUAL SKILLS — MANDATORY (every on-screen string is a RU/UZ pair)**: in a MANAGER spec EVERY string the manager actually sees on screen is written as a `RU` / `UZ` pair — buttons, popups, the text buttons shown INSIDE mock-up fences, AND format-line examples (`🌙 12 мая через 5 дн.` → `🌙 12 may 5 kundan keyin`). **The Uzbek is taken VERBATIM from the code that renders the string** (`_t(ru=…, uz=…)` in the feature's `templates/*.py`, plus `relative_date.py` / `weekday.py` for dates) — NEVER invented or machine-translated. Before writing, grep the feature's `_t(ru=…, uz=…)` to build the reference; sourcing from code DOUBLES as a drift audit (this practice caught real bugs: a wrong button LABEL `🟢 Пришла`→`🟢 Сдала`, and wrong UZ `Oylik`→`Hayz`, `Koki`→`Koklar`, `Mos kelmaydi`→`Mos emas`). **Carve-outs that stay SINGLE (no pair):** emoji-only buttons (`[🆕]`, `[1][2][3]`, `[⏮][◀]`) — identical in both languages — and sample data (names, cities, the illustrative date itself). **Carve-out that stays ENGLISH:** explanation prose written for the assistant (why-blocks, "who appears here" descriptions, `Blockquote: if…`) — the assistant re-expresses it in the manager's language, so a UZ dup is pointless. **Format:** one `Text buttons (RU / UZ): \`◀ Назад\` / \`◀ Orqaga\` · …` line directly under each mock-up fence that has text buttons; inline `/` pairs for single example lines. Each skill must pair every string it uses AT LEAST ONCE (the assistant opens ONE skill at a time, so each must be self-contained). `system/` twins stay English. **WHY:** the manager never reads the skill — the in-bot assistant reads it and answers in RU or UZ; an RU-only example would make it quote the Russian string to an Uzbek-speaking manager. The clean-test (`tests/libs/docs/`) caps technical tokens + 500 lines but does NOT check pairing — this is a manual gate at every spec write/finalize.
- **ASSISTANT DELIVERY = Skills, not rules**: the in-bot assistant receives ONLY the flat manager specs, delivered as Claude Code Skills. `setup_qa_assistant.sh` copies each `docs/<project>/<feature>.md` → `qa-assistant/.claude/skills/<project>-<feature>/SKILL.md` (one file = one skill; folder name `<project>-<feature>` avoids cross-project name collisions) plus a `specs-index` skill (table of contents). `docs/<project>/system/**` is NEVER copied — the assistant never sees technical specs. The generator is GENERIC (loops over a project list; adding a project = one line) and idempotent. `qa-assistant/.claude/settings.json` keeps `deny:[Edit,Write,Bash,NotebookEdit,Read]` and adds `allow:["Skill"]`. Progressive disclosure: only skill descriptions load at session start; a spec body loads only when its topic is asked.
- **PHASE COMPLETION — MANDATORY**: WHEN A PHASE IS DONE, YOU **MUST** DELETE ITS ROW FROM THE BACKLOG TABLE IN `.claude/rules/development-plan.md`. NO EXCEPTIONS. The backlog tracks ONLY pending work — completed phases live in `git log` + `docs/plans/`. Skipping this step is FORBIDDEN.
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
- **Structured logging** — every new or changed code path MUST emit `structlog` events. No logs = code rejected. Full rules in `.claude/rules/logging.md`: per-project `module` tag, full (untruncated) logs, manager attribution, 100% behavioural capture at INFO (every input/reply/button), no silent bot failure, dev=console / prod=JSON + log rotation.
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
