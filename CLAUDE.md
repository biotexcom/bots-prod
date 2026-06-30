# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) + потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax). Dependencies via `uv`.
- `.env` mirrors prod; `.env.test` for local dev (`ENV=test`).
- Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
- Test: `pytest tests/call_bot tests/libs tests/potential` (~15s); full `pytest tests/`.
- Lint/types: `/lint` (ruff + mypy + PyCharm).

## Development process — MANDATORY
Every feature moves through **Design → Plan → Execute → Post-work**, each a FRESH `/clear`'d session.
**The cycle, hand-off rules, stage detail + backlog live in `.claude/rules/process.md` (the route) + the `dev-*` skills it invokes. At the START of every session, read `process.md` and follow it EXACTLY.**

## Rules, skills & config are owner-governed — IMPORTANT
You MUST NOT create or edit `CLAUDE.md`, any `.claude/rules/*`, any skill (`.claude/skills/*` and the global `~/.claude/skills/*`), `.claude/settings.json`, `.claude/hooks/*`, or `.claude/commands/*` WITHOUT the owner's EXPLICIT permission for that specific change — even when you spot a genuine improvement. Do NOT apply it yourself; these files get better ONLY through the owner.
Sole exception to the "no edits" rule: an owner-authorized restructure phase (explicit sign-off).

## Propose improvements — never apply (owner decides)
Spotted a rule / skill / **command** that is broken, stale, contradictory, unused, or improvable — including «this skill or command should be hardened/verified with `/harden-skill`» or «this command itself needs fixing»? NOTE it as you go, then at the END of the stage surface ALL such items in the hand-off as ONE clear, separate **«⚠️ Owner — proposals»** block (each: what to fix · re-run · harden) so the owner can NEVER miss it. Propose ONLY — never apply without the owner's explicit go.
**Hardening / verifying a skill:** once the owner authorizes making an existing skill or slash-command reliable (or verifying one), use `/harden-skill <name>` — it tightens the gate into a per-step ledger, installs a pre-tested enforcement hook, and verifies it deterministically. It is the tool to use AFTER the owner's go (this owner-governed rule still applies) — never a licence to self-edit skills.

## Claude budget — bot surfaces (since 2026-06-15)
Bot's Claude features (`claude -p` / Agent SDK — potential normalizer + QA assistant) bill from a SEPARATE **$200/mo credit (Max 20x, API rates)** — NOT the subscription weekly limit. Exhaustion stops the bot's Claude features till refresh (managers see «Лимит запросов»; bot keeps running). Any change raising per-question token draw → check the "Agent SDK" line in Usage after deploy (levers if burning fast: lean memory · extra-usage top-up · cap history length).

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` BEFORE layer boundaries / placement / new services.
- **Design patterns** — read `python-design-patterns` BEFORE new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE SQL / query code.
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **State** — every per-user / per-session state lives in Redis; a bot restart MUST NOT lose any in-progress flow. Only truly process-local state (asyncio.Task strong-reference sets, lossy TTLCaches with acceptable post-restart cache miss) may live in memory.
- **Bilingual UI** — every trainee-facing string via `libs.core.i18n._t(ru, uz)` (hardcoded RU only for persisted enums, log names, exception messages, comments).
- **Structured logging** — every new/changed path MUST emit `structlog` events. Full rules: `.claude/rules/logging.md`.
- **Monorepo boundaries** — cross-project imports (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) FORBIDDEN; shared → `libs/` (drift-locked).
- **DRY** — extract duplication (in-project → `common/`; across → `libs/`; rule of three).
- **Architecture up front** — scalable patterns from the start, NO speculative abstraction (YAGNI). Stack LOCKED: modular monolith, layered via Dishka, in-process — NO microservices / broker / CQRS without sign-off.

## Spec sync — MANDATORY
- **SPEC SYNC — MANDATORY (TWO synced specs per feature)**: every feature owns a PAIR — `docs/<project>/<feature>.md` (**MANAGER spec**: 100% behaviour + EVERY outcome for a non-technical reader, RU/UZ, STRICT-RULE banner + screen mock-ups, NO code/variable names/DB columns — **this manager spec IS the in-bot assistant's Skill: one self-contained `SKILL.md` (≤500 lines, no bundled sub-files, so the read-only assistant needs no `Read`), with YAML frontmatter carrying a `description` of when the spec is relevant**) and `docs/<project>/system/<feature>.md` (**SYSTEM spec**: living technical reference — screens↔files, data, flows, invariants, every branch). **`system/` is MANDATORY; ALL technical detail lives there ONLY; the flat level is clean prose ONLY** — the assistant's Skills are generated from `docs/<project>/*.md` only (non-recursive), never `system/`.
- Both specs are DRAFTED in the Design doc, RE-REVIEWED in the Plan ("what result did we miss?"), and FINALIZED as the FINAL task of Execute to match shipped code 100%. One file = one feature (new feature → new pair, don't bloat an existing file). Spec sync touches `docs/<project>/` exclusively — NEVER `CLAUDE.md`/`.claude/rules/*.md`. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`.
- **ENGLISH SKILLS + RU/UZ STRINGS TABLE — MANDATORY**: a MANAGER skill is written ENTIRELY in English — the explanation prose AND the screen mock-ups (English placeholders; sample names transliterated; dates in English form, e.g. `🌙 25 May · in 5 days`). On-screen labels are referenced in prose by emoji + an English word (`🟢 Started`, `🤒 Treatment`). **EVERY Russian/Uzbek on-screen string lives ONLY in a per-skill reference table** — a `## All strings (RU / UZ)` section (grouped: buttons / popups / prompts / card-line formats) PLUS any `| State | RU | UZ |` format tables — with the **Uzbek taken VERBATIM from the code that renders it** (`_t(ru=…, uz=…)` in the feature's `templates/*.py`, plus `weekday.py` / `relative_date.py` for dates), NEVER invented or machine-translated. **ONE STRING = ONE TABLE per skill**: a string lives EITHER in "All strings" OR in a sole-source `| State | RU | UZ |` format table — NEVER in both; condition/logic tables (button colours, popup triggers, dispatch) reference a string by emoji + its English meaning (the "age is normal" popup → §"All strings"), never by an RU/UZ copy — duplicated copies are the prime drift source (8 real spec↔code drifts found 2026-06-10, ALL sat in duplicates while the canonical tables were correct). Before writing, grep the feature's `_t(ru=…, uz=…)` to build the table; sourcing from code DOUBLES as a drift audit (caught real bugs: wrong LABEL `🟢 Пришла`→`🟢 Сдала`, wrong UZ `Oylik`→`Hayz`, `Koki`→`Koklar`, `Mos kelmaydi`→`Mos emas`). **NO Russian anywhere outside those RU/UZ tables** — not in prose, not in mock-ups; the ONLY Cyrillic allowed outside the tables is a code-literal label identical in both languages (e.g. `ИМТ`). Emoji-only buttons (`[🆕]`, `[🌙💊]`, `[1][2][3]`) and sample data (names, cities) carry no language. **WHY:** the manager never reads the skill — the in-bot assistant reads it and answers in the manager's language by pulling the RU **or** UZ form from the table; an all-English skeleton means a Russian word can never leak into an Uzbek answer (the assistant's own `docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md` carries the matching runtime rule: reply in the manager's language, take labels from "All strings", mock-ups are dev-reference only). **ENFORCED by drift-lock tests** (`tests/libs/docs/`): Cyrillic outside the RU/UZ tables (loose pair lines allowed only inside "All strings"), a missing STRICT-RULE banner, or a body-table string duplicated inside "All strings" each FAIL the suite — so the style cannot silently regress. Coverage: `docs/potential/` + `docs/call/` (locks parametrize over `SKILL_PROJECTS` in `tests/libs/docs/test_manager_skills_english_only.py`) — when another project's specs adopt this style, ADD it to that tuple in the same phase. This SUPERSEDES the former rule (RU mock-ups + a `Text buttons (RU / UZ)` line under each fence + "pair every string ≥ once inline").
- **ASSISTANT DELIVERY = Skills, not rules**: the in-bot assistant receives ONLY the flat manager specs, delivered as Claude Code Skills. Each `docs/<project>/<feature>.md` has a committed verbatim copy at `ai/surfaces/qa-assistant/<project>/skills/<project>-<feature>/SKILL.md` (one folder per project = one local plugin, loaded via the SDK `plugins` option and auto-namespaced `<project>:<feature>`); the engine injects the assistant brain (`ai/surfaces/qa-assistant/CLAUDE.md`) as `system_prompt` with `setting_sources=[]`. `docs/<project>/system/**` is NEVER shipped. A drift-lock (`tests/libs/docs/test_qa_skills_mirror_docs.py`) asserts each committed skill copy is byte-identical to its `docs/` spec, so the canonical spec stays the single source of truth. Per-surface permissions are programmatic (`disallowed_tools` = `Edit, Write, Bash, NotebookEdit, Read`). Progressive disclosure: only skill descriptions load at session start; a spec body loads only when its topic is asked.

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the slash commands. Fix every finding. No deploy without a clean audit.

## Git workflow
- `master` = dev (all work here). `main` = prod (deploy via `git merge master` → push).
- Direct commits to `main` FORBIDDEN. No feature branches. Rollback via `git revert` / `git reset`.
- **Commits & deploys:** only the dev cycle's OWN commits are pre-authorized (Execute checkpoint, Post-work fix, every stage's hand-off/backlog). Any OTHER commit, any PUSH, any DEPLOY → owner's explicit ask.

## Reference paths
- Dev-process route: `.claude/rules/process.md`; stage skills: `.claude/skills/dev-*`.
- Backlog: `docs/development/backlog.md`. Designs+plans: `docs/development/plans/`. Hand-offs: `docs/development/handoff/`.
- Business specs: `docs/call/`, `docs/potential/`, `docs/visa/`, `docs/webapp/`. Project rules (auto-loaded): `.claude/rules/*.md`.

## Markdown style
No blank lines between bullet items. One blank line before tables and headings only.
