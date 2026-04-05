---
paths:
  - "webapp/**"
---
# Webapp (Telegram Mini App)
Before writing webapp code, read the relevant skills:
- `~/.claude/skills/webapp-architecture/SKILL.md` — folder structure, component pattern, state, router
- `~/.claude/skills/webapp-styles/SKILL.md` — Telegram theme CSS vars, safe areas, viewport height
- `~/.claude/skills/vanilla-js-modern/SKILL.md` — ES2020-2025 patterns, async, ESM modules
- `~/.claude/skills/telegram-webapp/SKILL.md` — SDK lifecycle, initData auth, MainButton, CloudStorage
- `~/.claude/skills/mobile-form-ux/SKILL.md` — inputmode, touch targets 44px, keyboard scroll, validation
- `~/.claude/skills/js-performance/SKILL.md` — layout thrashing, event delegation, composite animations
- `~/.claude/skills/webapp-testing/SKILL.md` — DevTools setup, Eruda, manual testing checklist
- `frontend-design` plugin — production-grade UI design, polished components
## CRITICAL
1. **No frameworks** — vanilla JS + ESM modules. No React, Vue, Svelte, jQuery, lodash
2. **No build tools** — no webpack, vite, esbuild. Pure ESM served directly by Caddy
3. **API → State → UI** — UI never calls fetch() directly. State mediates all data access
4. **Component pattern** — every screen/component is a factory function returning `{ el, destroy }`. `destroy()` cleans up ALL listeners (AbortController), timers, subscriptions, Telegram SDK handlers
5. **Telegram lifecycle** — `ready()` before any async work, `expand()`, `disableVerticalSwipes()` with version check
## HIGH
6. **textContent not innerHTML** — for any user-provided data (XSS prevention + performance)
7. **`inputmode="numeric"`** for whole numbers (age, height, weight), NOT `type="number"` (spinner, empty value bug)
8. **`font-size: 16px`** minimum on inputs — prevents iOS auto-zoom on focus
9. **Touch targets 44px** minimum height — Apple HIG
10. **CSS theme vars only** — `var(--tg-theme-*)` for colors, `var(--tg-viewport-stable-height)` not `100vh`, `var(--tg-safe-area-inset-*)` not `env(safe-area-inset-*)`
11. **Submit via fetch** with `Authorization: tma ${tg.initData}` header, never `<form action="...">`
12. **Native `<select>`** for dropdowns — opens OS picker, better than custom JS
## MEDIUM
13. **File limit: <200 lines** per file. Split when approaching
14. **Passive scroll listeners** — `{ passive: true }` on scroll/touch handlers
15. **Animate only transform/opacity** — composite-only properties for 60fps on mobile
16. **`enterkeyhint="next"/"done"`** — keyboard action button guides user through form
17. **Test on real phone** — Desktop Telegram hides iOS/Android bugs. Always verify on mobile
## Project structure
Update when adding new files.
```
webapp/
├── index.html                   # Entry point — loads SDK + app.js as ESM module
├── app.js                       # Boot: tg lifecycle, parse contact_id, API fetch or mock fallback, mount form, wire MainButton/BackButton
├── biome.json                   # Biome 2.4.10 linter + formatter config
├── jsconfig.json                # JSDoc type checking (checkJs + strict)
├── PROGRESS.md                  # Webapp progress (separate from call-bot)
├── src/
│   ├── config.js                # API_URL, IS_DEV detection
│   ├── mock.js                  # Hardcoded mock contact data for dev mode
│   ├── i18n.js                  # Bilingual labels/placeholders/errors (ru/uz), COUNTRY_CODES, TEXTS (W3 screen texts)
│   ├── validation.js            # Pure validation rules (name, age, height, weight) + toTitleCase
│   ├── form-tracker.js          # Dirty tracking — compares current vs initial values
│   ├── phone-validation.js      # validatePhoneNumber, validateUsername, PHONE_LENGTHS
│   ├── phone-manager.js         # createPhoneManager — phone list state + business rules (add/remove/primary/dirty)
│   ├── api/
│   │   ├── client.js            # apiCall(path, opts) — fetch + Authorization tma header, 10s timeout, ApiError class
│   │   └── form.js              # getForm(id), updateForm(id, data) — typed API calls to /form/{id}
│   ├── ui/
│   │   ├── screens/
│   │   │   ├── edit.js          # Edit form screen — 8 contact fields + phone section + validation + dirty tracking
│   │   │   ├── edit-phones.js   # Phone section orchestrator — wires manager + list + sheet, dispatches change events
│   │   │   ├── load-error.js    # Load error screen (⚠️ icon + message + retry button)
│   │   │   └── success-overlay.js # Success overlay (green ✓ + text → 0.5s → close)
│   │   └── components/
│   │       ├── field.js         # Text input field (label + input + error slot + showError/clearError)
│   │       ├── select-field.js  # Native <select> wrapper (label + select + chevron)
│   │       ├── phone-list.js    # Phone list section (rows + add button + event delegation + rerender)
│   │       ├── phone-sheet.js   # Bottom sheet for phone edit/add (validation + callbacks + toggles)
│   │       ├── toggle-row.js    # iOS-style toggle switch (extracted from phone-sheet)
│   │       ├── skeleton.js      # Shimmer loading skeleton (2-section layout)
│   │       └── toast.js         # Error toast (auto-hide, inline CSS injection)
│   └── utils/
│       ├── dom.js               # el(tag, className, text) helper
│       └── phone.js             # findCountry, formatPhone, assemblePhone, stripDialCode
├── css/
│   ├── base.css                 # Reset, Telegram theme vars, spacing system, typography
│   ├── form.css                 # iOS-style grouped sections, field rows, select chevron, form-disabled
│   ├── phone.css                # Phone list, bottom sheet, toggles, username field
│   ├── skeleton.css             # Shimmer @keyframes animation
│   └── states.css               # Load-error + success-overlay screen styles
├── assets/                      # Icons, images (future: Telegram/WhatsApp SVGs)
└── tests/                       # Unit tests (node:test)
    ├── mock.test.js             # Mock data structure validation
    ├── i18n.test.js             # i18n labels, cities, blood types, errors, TEXTS coverage
    ├── validation.test.js       # Validation rules: name, numeric, validateAll, toTitleCase
    ├── form-state.test.js       # Dirty tracking: isDirty, getChanges
    ├── api-client.test.js       # apiCall: auth header, error handling, timeout
    ├── api-form.test.js         # getForm/updateForm: URL, method, body
    ├── load-error.test.js       # Load-error screen: structure, retry callback
    ├── success-overlay.test.js  # Success overlay: structure, timer, destroy
    ├── phone-validation.test.js # Phone number + username validation rules
    ├── phone-manager.test.js    # Phone manager state + business rules
    └── phone-utils.test.js      # Shared phone utility functions
```
