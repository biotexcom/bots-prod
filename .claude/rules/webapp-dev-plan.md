---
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
9. `~/.claude/skills/ios-telegram-style/SKILL.md` — iOS native design system: grouped tables, cells, toggles, drill-down pickers, transitions, gestures, haptics
### 1.2 Plan review AFTER writing, BEFORE implementation
Run `/webapp-audit` on the plan — it reads all 9 skills and checks against each.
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
3. `/webapp-audit` — check code against all 7 webapp skills + testing checklist
4. `/commit` — commit the result
5. `/progress` — update `webapp/PROGRESS.md`
## 3. Tools
- **Linter/formatter:** Biome 2.4.10 (`~/.local/bin/biome`), config in `webapp/biome.json`
- **Type checking:** JSDoc + `// @ts-check`, config in `webapp/jsconfig.json`
- **IDE:** PyCharm Professional with Biome plugin
- **Dev server:** Python `http.server` or Caddy for local dev
- **Tunnel:** Telegram test environment (HTTP OK) or Cloudflare Tunnel for mobile
## 4. Completed phases
W1–W11: see `webapp/PROGRESS.md` and `git log --oneline`.
## 5. Pending phases
Plans saved to `docs/plans/YYYY-MM-DD-webapp-phaseN-<name>.md`
#### W12: Frontend performance — code splitting + embedded data support
Goal: faster initial render via code splitting (defer parse/compile of unused modules) + client-side support for server-embedded data.
1. **`app.js` embedded data check** — before `loadAndMount()`, check `document.getElementById("__DATA__")`. If present: `JSON.parse(textContent)` → `mountForm()` directly (skip skeleton + fetch). Else: existing flow (skeleton → fetch → mount)
2. **`index.html` marker** — add `<!--__DATA__-->` comment in `<head>` for server-side replacement
3. **Code splitting (dynamic imports)** — convert static imports to dynamic `import()` for push screens not needed at initial render: `phone-edit.js`, `phone-edit-actions.js`, `phone-edit-messaging.js`, `edit-pickers.js` (ios-picker.js), `success-overlay.js`, `load-error.js`. These modules are only used when user taps a cell or saves. Saves ~5-15ms parse/compile time at startup (modulepreload still fetches them, but browser defers parse/compile until `import()` is called). Update `index.html` modulepreload list accordingly — move code-split modules from `modulepreload` to regular `preload` (fetch but don't compile)
4. **Navbar "Сохранить" disabled until dirty** — `edit.js` navbar "Сохранить"/"Saqlash" button starts `disabled` (grayed out, no pointer events). When form becomes dirty (any field changed or phone added/removed/edited), enable both navbar button AND MainButton. When form returns to clean state — disable both. CSS: `.ios-navbar__btn:disabled { opacity: 0.3; pointer-events: none }`. Wire `checkDirty()` in `mount-form.js` to toggle `saveBtn.disabled` alongside MainButton show/hide
5. **Tests** — test embedded data path in app.js: when `#__DATA__` element exists, mountForm called directly without fetch. Update edit.js tests to reflect removed save button
Rules to update: `webapp.md` (project structure)
Specs to update: none (no business logic change)
