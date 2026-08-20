---
paths:
  - "webapp/**"
---
# Webapp (Telegram Mini App)
Before writing webapp code, read the relevant parts. Every path below is
REPO-ROOT-relative (`/root/clinic-bot/.claude/skills/…`), not relative to this
rule file — resolving them against `webapp/` gives a directory that does not exist:
- `.claude/skills/building-webapps/architecture.md` — folder structure, component pattern, state, router
- `.claude/skills/building-webapps/styles.md` — Telegram theme CSS vars, safe areas, viewport height
- `.claude/skills/building-webapps/js.md` — ES2020-2025 patterns, async, ESM modules
- `.claude/skills/building-telegram-bots/miniapp.md` — SDK lifecycle, initData auth, MainButton, CloudStorage
- `.claude/skills/building-webapps/forms.md` — inputmode, touch targets 44px, keyboard scroll, validation
- `.claude/skills/building-webapps/js-perf.md` — layout thrashing, event delegation, composite animations
- `.claude/skills/building-webapps/webapp-testing.md` — DevTools setup, Eruda, manual testing checklist
- `frontend-design` plugin — production-grade UI design, polished components
- `.claude/skills/building-webapps/ios.md` — iOS native design system: grouped tables, cells, toggles, pickers, transitions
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
12. **Drill-down pickers** — `pushPicker()` for all selection fields (city, children_count, cesarean_count, blood_type, country code). Pushes a fullscreen checkmark list via nav stack, auto-pops on selection. No native `<select>`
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
├── index.html                   # Entry point — loads SDK + css/ios.css + app.js as ESM module
├── app.js                       # Boot: tg lifecycle, nav stack, skeleton → API fetch → mountForm. Loading/error handling
├── biome.json                   # Biome 2.4.10 linter + formatter config
├── jsconfig.json                # JSDoc type checking (checkJs + strict)
├── PROGRESS.md                  # Webapp progress (separate from call-bot)
├── src/
│   ├── config.js                # API_URL, IS_DEV detection
│   ├── mock.js                  # Hardcoded mock contact data for dev mode
│   ├── nav.js                   # createNavStack(container) — push/pop navigation with 350ms transitions, scroll save/restore, BackButton management
│   ├── nav-swipe.js             # enableEdgeSwipe() — iOS edge swipe back gesture (20px zone, 35% threshold)
│   ├── mount-form.js            # mountForm(deps, data) — MainButton/BackButton wiring, save flow, success overlay
│   ├── i18n.js                  # Bilingual labels/placeholders/errors (ru/uz), COUNTRY_CODES, TEXTS
│   ├── validation.js            # Pure validation rules (name, age, height, weight) + toTitleCase
│   ├── form-tracker.js          # Dirty tracking — compares current vs initial values
│   ├── phone-validation.js      # validatePhoneNumber, validateUsername, PHONE_LENGTHS
│   ├── phone-manager.js         # createPhoneManager — phone list state + business rules (add/remove/primary/dirty)
│   ├── api/
│   │   ├── client.js            # apiCall(path, opts) — fetch + Authorization tma header, 10s timeout, ApiError class
│   │   ├── form.js              # getForm(id), updateForm(id, data), createContact(data) — typed API calls
│   │   └── error.js             # reportError(message, stack) — fire-and-forget POST to /api/webapp/error, 5s dedup
│   ├── ui/
│   │   ├── icons.js             # SVG icon paths + colors per field — 29x29 colored squares with white SVG inside
│   │   ├── screens/
│   │   │   ├── edit.js          # Edit form screen — orchestrates 3 sections, dirty tracking, public API
│   │   │   ├── edit-badges.js   # createPhoneBadges() — star/Telegram/WhatsApp SVG badge rendering
│   │   │   ├── edit-pickers.js  # displayCity/displayBloodType + createPickerOpeners() — 4 drill-down pickers
│   │   │   ├── edit-phones.js   # createPhoneSection() — phone list rows, badges, footer, rerenderPhones
│   │   │   ├── edit-events.js   # wireFormEvents() — delegated focusin/keydown/focusout/input handlers
│   │   │   ├── phone-edit.js    # Phone edit push screen — navbar, country/phone/messaging sections, handlers
│   │   │   ├── phone-edit-actions.js   # createActionButtons() — Make Primary + Delete buttons
│   │   │   ├── phone-edit-messaging.js # createMessagingSection() — Telegram/WhatsApp toggles + username
│   │   │   ├── load-error.js    # Load error screen (icon + message + retry button)
│   │   │   └── success-overlay.js # Success overlay (green checkmark + text → 0.5s → close)
│   │   └── components/
│   │       ├── ios-cell.js      # 44px cell row — label + value + icon + chevron, pressed state
│   │       ├── ios-input-cell.js # Inline right-aligned input cell — em dash placeholder, 16px font
│   │       ├── ios-toggle.js    # iOS toggle switch — 51x31, squeeze animation, haptic feedback
│   │       ├── ios-picker.js    # pushPicker() — drill-down fullscreen list with checkmark selection, auto-pop
│   │       ├── ios-navbar.js    # Navigation bar — Cancel/Title/Done buttons
│   │       ├── ios-section.js   # Grouped table section — white card on gray background, 10px radius, section header + error
│   │       ├── ios-skeleton.js  # Shimmer loading skeleton with pulse animation
│   │       └── ios-toast.js     # Toast notification with backdrop-blur
│   └── utils/
│       ├── dom.js               # el(tag, className, text) helper
│       └── phone.js             # findCountry, formatPhone, assemblePhone, stripDialCode
├── css/
│   └── ios.css                  # Single CSS file — iOS token system (--ios-* vars), Inter font, dark mode, Retina separators, desktop adaptation
├── assets/                      # Icons, images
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
    ├── phone-utils.test.js      # Shared phone utility functions
    └── error-reporter.test.js   # reportError: dedup, payload, fire-and-forget
```
