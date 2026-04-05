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
### W5: iOS redesign — full UI rewrite
Full visual redesign to look like native iOS Settings.app. Business logic (validation.js, phone-manager.js, form-tracker.js, api/, i18n.js, phone-validation.js) stays unchanged — only CSS, components, screens, navigation, app.js are rewritten.
Design spec: `docs/plans/2026-04-05-webapp-ios-redesign-design.md`
Reference demo: `/tmp/ios-mockup/03-full-demo.html`
Reference skill: `~/.claude/skills/ios-telegram-style/` (read SKILL.md + all references/)
1. **css/ios.css** — single CSS file replacing 5 old ones. Full iOS token system (--ios-* vars), Inter font (Google Fonts), 17px body with -0.41px letter-spacing, 10px section radius, 20px inset, 44px cells, 0.33-0.5px Retina separators, dark mode via [data-theme], reduced motion, desktop adaptation (hover:hover — 15px font, 38px cells, 25x25 icons)
2. **src/nav.js** — `createNavStack(container)` push/pop navigation. 350ms cubic-bezier(0.2,0.9,0.3,1), -30% parallax, 7% dimming overlay, scroll save/restore, BackButton auto-management, edge swipe back (20px zone, 35% threshold)
3. **src/ui/icons.js** — SVG paths + colors for each field (Heroicons-style). 29x29 colored squares with white SVG inside. Chevron as SVG data URI in CSS. User will replace icon paths later
4. **8 iOS components** (src/ui/components/) — ios-cell.js (44px, label+value+icon+chevron, pressed states), ios-input-cell.js (inline right-aligned input, em dash placeholder), ios-toggle.js (51x31, squeeze effect, haptic), ios-picker.js (pushPicker — drill-down checkmark list), ios-navbar.js (Cancel/Title/Done), ios-section.js (section+header+error helper), ios-skeleton.js (shimmer), ios-toast.js (backdrop-blur)
5. **edit.js rewrite** — 3 sections: Personal Info (4 input-cells), Details (4 picker-cells → pushPicker), Phones (phone rows + Add Phone). Validation on blur → section-level errors. Dirty tracking via form-tracker + phone-manager
6. **phone-edit.js** — new push screen (replaces bottom sheet). Navbar Cancel/Done, country picker (nested push depth 3), phone input, Telegram/WhatsApp toggles with username, Make Primary (tint text) + Delete (destructive text → tg.showConfirm)
7. **app.js rewrite** — nav stack boot, skeleton → API fetch → mount form, MainButton (hidden until dirty), BackButton via nav stack, haptic integration, theme switching
8. **Cleanup** — delete old CSS (base/form/phone/skeleton/states.css), old components (field/select-field/phone-list/phone-sheet/toggle-row/skeleton/toast.js), old screens (edit-phones.js). Update index.html, webapp.md rules, edit-form.md spec, PROGRESS.md
9. **Tests** — nav.js (push/pop/BackButton/scroll), ios-picker.js (selection/auto-pop), phone-edit.js (validate/save/cancel/delete), icons.js (all fields mapped). Existing 121 tests unchanged
