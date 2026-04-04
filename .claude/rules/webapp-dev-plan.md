``---
paths:
  - "webapp/**"
---
# Webapp Development Plan
All content in this file MUST be in English.
## 1. Plan writing
### 1.1 Skill checklist BEFORE writing plan
Read each skill ONE BY ONE before writing plan or code:
1. `~/.claude/skills/webapp-architecture/SKILL.md` — folder structure, component pattern, state, router
2. `~/.claude/skills/webapp-styles/SKILL.md` — TG theme CSS vars, safe areas, viewport height
3. `~/.claude/skills/vanilla-js-modern/SKILL.md` — ES2020-2025 patterns, async, ESM
4. `~/.claude/skills/telegram-webapp/SKILL.md` — SDK lifecycle, initData auth, MainButton
5. `~/.claude/skills/mobile-form-ux/SKILL.md` — inputmode, touch targets, keyboard, validation
6. `~/.claude/skills/js-performance/SKILL.md` — layout thrashing, event delegation, animations
7. `~/.claude/skills/webapp-testing/SKILL.md` — DevTools, Eruda, testing checklist
8. `frontend-design` plugin skill — production-grade UI design, polished components
### 1.2 Plan review AFTER writing, BEFORE implementation
Run `/webapp-audit` on the plan — it reads all 7 skills and checks against each.
## 2. Development workflow
### 2.1 Development cycle (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear
2. **Plan** — `superpowers:writing-plans` for implementation plan
3. **Review plan** — read skills per section 1 above
4. **Execute** — `superpowers:subagent-driven-development`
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
3. `/webapp-audit` — check code against all 7 webapp skills + testing checklist
4. `/commit` — commit the result
5. `/progress` — update `webapp/PROGRESS.md`
## 3. Tools
- **Linter/formatter:** Biome 2.4.10 (`~/.local/bin/biome`), config in `webapp/biome.json`
- **Type checking:** JSDoc + `// @ts-check`, config in `webapp/jsconfig.json`
- **IDE:** PyCharm Professional with Biome plugin
- **Dev server:** Python `http.server` or Caddy for local dev
- **Tunnel:** Telegram test environment (HTTP OK) or Cloudflare Tunnel for mobile
## 4. Pending phases
Plans saved to `docs/plans/YYYY-MM-DD-webapp-phaseN-<name>.md`
### W1: Scaffold + form UI
HTML structure, CSS, 8 form fields (4 text inputs + 4 dropdowns), layout. Hardcoded mock data for development — no API calls.
1. **index.html** — entry point, loads app.js as ESM module
2. **Form layout** — 4 text inputs (name, age, height, weight) + 4 native `<select>` (city, children_count, cesarean_count, blood_type)
3. **CSS** — Telegram theme vars, safe areas, 44px touch targets, 16px font on inputs, form styling
4. **Component structure** — field factory, select wrapper per `webapp.md` component pattern
5. **Mock data** — hardcoded contact object for visual development
Result: form visible in browser with mock data, no functionality.
Business logic spec: `docs/webapp/edit-form.md`
Can run in parallel with Phase 75 (API).
### W2: Validation + i18n
On-blur and on-submit validation, bilingual error messages, form state management.
1. **Validation engine** — per-field rules from spec (name: 3–100 chars, Cyrillic/Latin only, max 3 words; age: 0–100; etc.)
2. **On blur** — validate when user leaves field, show error under field
3. **On submit** — validate all fields, highlight all errors
4. **i18n** — all labels, placeholders, error messages bilingual (ru/uz) based on Telegram language_code
5. **Form states** — ready, saving, error (state machine)
6. **Tests** — node:test for validation rules, i18n
Can run in parallel with Phase 75 (API).
### W3: Telegram SDK + API client
Connect to Telegram lifecycle and real API. Loading skeleton.
Depends on: Phase 75 (API endpoints ready)
1. **Telegram SDK** — ready(), expand(), disableVerticalSwipes(), MainButton "Обновить"/"Yangilash", BackButton, theme adaptation
2. **API client** — fetch wrapper with `Authorization: tma ${initData}`, error handling
3. **Loading skeleton** — grey placeholders matching form layout during data fetch
4. **Form states** — loading → load_error → ready → saving → success/error (full cycle)
5. **MainButton logic** — hidden until form changed, showProgress during save, close on success
6. **Tests** — node:test for API client, state transitions
After W3: Phase 76 (bot integration) connects everything.
### W4: Phone management in Mini App
Depends on: W3 (API client + SDK ready) + Phase 75 (phone endpoints)
1. **Phone list** — display all phones with country flag, number, ⭐📱💬 icons below main fields
2. **Add phone** — country code dropdown (🇺🇿 default, 7 countries) + number input (`inputmode="tel"`) + Telegram/WhatsApp toggles + username field
3. **Edit phone** — tap to expand inline: edit number, toggles, username, "Make primary", "Delete"
4. **Validation** — digits only, length per country code on frontend; `phonenumbers` on backend
5. **Primary logic** — first phone auto-primary, can't delete primary, can't delete only phone
6. **Tests** — node:test for phone validation, primary logic, add/edit/delete states
Business logic spec: `docs/webapp/edit-form.md` (Phones section)
