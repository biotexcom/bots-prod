---
paths:
  - "webapp/**"
---
# Webapp Development Plan
All content in this file MUST be in English.
## 1. Plan writing
### 1.1 Reading checklist BEFORE writing plan
Read each part ONE BY ONE before writing plan or code. Every path below is
REPO-ROOT-relative (`/root/clinic-bot/.claude/skills/…`), not relative to this
rule file — resolving them against `webapp/` gives a directory that does not exist:
1. `.claude/skills/building-webapps/architecture.md` — folder structure, component pattern, state, router
2. `.claude/skills/building-webapps/styles.md` — TG theme CSS vars, safe areas, viewport height
3. `.claude/skills/building-webapps/js.md` — ES2020-2025 patterns, async, ESM
4. `.claude/skills/building-telegram-bots/miniapp.md` — SDK lifecycle, initData auth, MainButton
5. `.claude/skills/building-webapps/forms.md` — inputmode, touch targets, keyboard, validation
6. `.claude/skills/building-webapps/js-perf.md` — layout thrashing, event delegation, animations
7. `.claude/skills/building-webapps/webapp-testing.md` — DevTools, Eruda, testing checklist
8. `frontend-design` plugin skill — production-grade UI design, polished components
9. `.claude/skills/building-webapps/ios.md` — iOS native design system: grouped tables, cells, toggles, drill-down pickers, transitions, gestures, haptics
### 1.2 Plan review AFTER writing, BEFORE implementation
Read the 7 dimensions' parts listed in §1.1 and check the PLAN against each yourself.
Do NOT run `/webapp-audit` here: it reads `.js`/`.css`/`.html` under `webapp/` and has no
way to read a plan document, so pointing it at one returns nothing. It belongs in §2.4,
after the code exists.
## 2. Development workflow
### 2.1 Development cycle (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear
2. **Plan** — `superpowers:writing-plans` for implementation plan
3. **Review plan** — read skills per section 1 above
4. **Execute** — implement tasks from plan directly in main context. No subagents — they lose context and skip details
5. **Post-work** — mandatory sequence below
6. **/clear** between phases — previous phase context is noise
### 2.2 Spec files = business logic (MANDATORY, same as Python bot)
Files in `docs/webapp/` describe **business logic**, not code. Single source of truth for UI behavior, field rules, screen flows, button states.
- **After every phase:** update specs to match implementation. Delete outdated, add new behavior
- **In every phase plan:** last task MUST list which `docs/webapp/` files to create or update
- A phase is NOT complete until specs match the code
### 2.3 Rules sync (MANDATORY)
When a phase adds new patterns, technologies, or conventions — update `.claude/rules/webapp.md` and `.claude/rules/webapp-dev-plan.md`. Examples:
- New screen type → add to project structure in `webapp.md`
- New tool (test runner, bundler) → add to Tools section in `webapp-dev-plan.md`
- New shared component pattern → add to rules or create new skill
These rules apply to ALL webapp projects (call-bot, visa-bot, future apps). Keep them generic — project-specific details go in `docs/webapp/`
### 2.4 Post-work sequence (webapp-specific — never skip, never reorder)
1. `/webapp-lint` — Biome lint + format
2. `/webapp-test` — write and run unit tests (node:test)
3. `/webapp-audit` — check code against all 7 webapp dimensions + testing checklist
4. `/commit` — commit the result
5. `/progress` — update `webapp/PROGRESS.md`
## 3. Tools
- **Linter/formatter:** Biome 2.4.10 (`~/.local/bin/biome`), config in `webapp/biome.json`
- **Type checking:** JSDoc + `// @ts-check`, config in `webapp/jsconfig.json`
- **IDE:** PyCharm Professional with Biome plugin
- **Dev server:** Python `http.server` or Caddy for local dev
- **Tunnel:** Telegram test environment (HTTP OK) or Cloudflare Tunnel for mobile
## 4. Completed phases
W1–W12: see `webapp/PROGRESS.md` and `git log --oneline`.
## 5. Pending phases
Plans saved to `docs/plans/YYYY-MM-DD-webapp-phaseN-<name>.md`
#### W13: Add contact form (create mode)
Goal: Mini App supports creating new contacts (not just editing). Trainee opens from "➕ Добавить анкету" button in batch → empty form → fills fields → POST → contact created.
1. **Create mode in `app.js`** — detect URL without `contact_id` (e.g. `/webapp?mode=create`). Skip `getForm()` fetch, mount empty form directly. Show "Добавить анкету" / "Anketa qo'shish" as title and MainButton text instead of "Сохранить"
2. **`api/form.js` — `createContact(data)`** — new function: `POST /api/webapp/contact` with form data + phones. Returns `{ contact_id }`. Reuse existing `apiCall()`
3. **`mount-form.js` — create vs edit save flow** — if create mode: call `createContact()` instead of `updateForm()`. On success: show success overlay → close Mini App
4. **Validation** — same validation rules as edit. At least name + one phone required for create
5. **Tests** — test create mode detection in app.js, test createContact API call, test mount-form create flow
Rules to update: `webapp.md` (project structure — add createContact to api/form.js)
Specs to create: `docs/webapp/add-contact.md` (create mode flow, required fields, validation, success behavior, URL params)
Specs to update: `docs/webapp/edit-form.md` (add create mode section — shared form, different save flow)
