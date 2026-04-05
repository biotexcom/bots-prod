# Webapp iOS Redesign — Design Spec
Full UI redesign of the Telegram Mini App contact editing form to look like native iOS Settings.app. Business logic untouched — only the visual/interaction layer is rewritten.
## Scope
**Rewrite:** All CSS, UI components, screens, navigation, app.js boot
**Keep unchanged:** validation.js, phone-validation.js, phone-manager.js, form-tracker.js, api/client.js, api/form.js, i18n.js, config.js, mock.js, utils/dom.js, utils/phone.js (121 tests preserved)
**Delete:** css/base.css, css/form.css, css/phone.css, css/skeleton.css, css/states.css, all files in src/ui/components/ (field.js, select-field.js, phone-list.js, phone-sheet.js, toggle-row.js, skeleton.js, toast.js), src/ui/screens/edit-phones.js, src/ui/screens/load-error.js, src/ui/screens/success-overlay.js
**Reference skill:** `~/.claude/skills/ios-telegram-style/` — all CSS tokens, component specs, navigation patterns, gesture handling from this skill
**Reference demo:** `/tmp/ios-mockup/03-full-demo.html` — approved visual mockup
## 1. CSS Foundation
Single file `css/ios.css` replaces all 5 current CSS files.
### Token system (from ios-telegram-style skill css-tokens.md)
- Page bg: `--tg-theme-secondary-bg-color` fallback `#f2f2f7`
- Section bg: `--tg-theme-section-bg-color` fallback `#ffffff`
- Text primary/secondary: `--tg-theme-text-color`, `--tg-theme-hint-color`
- Tint: `--tg-theme-link-color` fallback `#007aff`
- Separator: `--tg-theme-section-separator-color` fallback `rgba(60,60,67,0.29)`
- Cell height: 44px, section radius: 10px, section inset: 20px, section gap: 35px
- Separator: 0.33px (3x Retina) / 0.5px (2x) / 1px (1x), inset 16px (no icon) / 52px (with icon)
- Toggle: 51x31px, green `#34c759` light / `#30d158` dark
- Pressed state: `rgba(0,0,0,0.05)` instant, 300ms fade-out
- Push transition: 350ms `cubic-bezier(0.2, 0.9, 0.3, 1)`
### Typography
- Font: Inter (Google Fonts) + system-ui fallback (SF Pro on iOS)
- Body: 17px, line-height 22px, letter-spacing -0.41px
- Section header: 13px, UPPERCASE, hint color, letter-spacing -0.08px
- `font-feature-settings: "cv01", "cv02", "cv03", "cv04"` for Inter
### Desktop adaptation
```css
@media (hover: hover) and (min-width: 431px) {
  /* Smaller sizes: 15px font, 38px cells, 25x25 icons, 42x26 toggle */
}
```
Detection via `hover: hover` (touch devices don't support hover) + `min-width: 431px`.
### Other
- `-webkit-tap-highlight-color: transparent` globally
- No `-webkit-overflow-scrolling: touch` (no-op since iOS 13)
- Scrollbar CSS only affects desktop (iOS ignores `::-webkit-scrollbar`)
- `@media (prefers-reduced-motion: reduce)` — cross-fades 150ms instead of slides
- Dark mode via `[data-theme="dark"]` — set from `Telegram.WebApp.colorScheme`
- Max-width 430px centered on desktop
## 2. SVG Icon System
New file `src/ui/icons.js` — exports SVG paths + colors for each field.
### Icon mapping
| Field | Icon style | Background color |
|---|---|---|
| name | Person silhouette | `#007AFF` blue |
| age | Calendar | `#FF9500` orange |
| height | Ruler / arrows up-down | `#5856D6` indigo |
| weight | Scale | `#AF52DE` purple |
| city | Map pin | `#FF3B30` red |
| blood_type | Heart / drop | `#FF2D55` pink |
| children_count | Two people | `#34C759` green |
| cesarean_count | Medical cross | `#5AC8FA` teal |
| phone (in list) | Phone | `#34C759` green |
| add phone | Plus in circle | Standalone tint color (no square bg) |
### Specs
- Icon container: 29x29px, border-radius 6px, colored background
- SVG inside: white fill, ~18x18px, viewBox 0 0 24 24
- Source: Heroicons (MIT) — inline SVG paths, replaceable by user
- Desktop: 25x25px container, 15x15 SVG (via media query)
### Chevron
SVG data URI in CSS variable `--ios-chevron`. Color `#C7C7CC`, stroke-width 2, rounded caps, 8x13px.
## 3. Navigation Stack
New file `src/nav.js` — `createNavStack(container)`.
### Push animation
- New screen: `translateX(100% → 0)`, 350ms, `cubic-bezier(0.2, 0.9, 0.3, 1)`
- Current screen: `translateX(0 → -30%)`, same timing
- Dimming overlay on background screen: opacity 0 → 0.07
- Left-edge shadow on entering screen
- `will-change: transform` added before animation, removed after
### Pop animation
- Reverse of push
- Scroll position restored via double `requestAnimationFrame`
### BackButton integration
- Depth > 1 → `tg.BackButton.show()`, onClick → `pop()`
- Depth == 1 (root) → `tg.BackButton.hide()`, separate handler → `tg.close()`
- Named handlers for proper `offClick` cleanup
### Edge swipe (optional, can defer)
- Touch from left 20px edge → interactive pop
- 35% threshold to complete pop
- `{ passive: true }` on touch handlers
### Screen lifecycle
- Each pushed screen gets `{ el, id, destroy }` in stack
- `destroy()` cleans up AbortController, timers, Telegram SDK handlers
- `display: none` on hidden screens (performance)
### Max depth
- Main → Picker = 2
- Main → Phone Edit → Country Picker = 3
## 4. UI Components
All in `src/ui/components/`, factory pattern returning `{ el, destroy }`.
### ios-cell.js
- 44px min-height, label + value + SVG chevron
- Colored icon square (29x29) when icon config provided
- Separator via `::before` pseudo-element (inset 16px or 52px with icon)
- Pressed state: instant gray bg, 300ms fade-out (JS event delegation)
- Variants: `--static` (no press), `--input` (no press, cursor text), `--action` (opacity 0.3 on press)
### ios-input-cell.js
- Extends cell layout: label left, right-aligned `<input>`, no border
- Em dash `\u2014` placeholder
- `caret-color: var(--ios-tint)`
- `inputmode="numeric"` for age/height/weight
- `enterkeyhint="next"` / `"done"`
- `font-size: 17px` (prevents iOS zoom)
### ios-toggle.js
- 51x31px track, 27px knob, green on / transparent-gray off
- Squeeze effect: knob widens to 33px on press
- Haptic: `impactOccurred("medium")` on change
- `<label>` wrapping hidden `<input type="checkbox">`
### ios-picker.js
- `pushPicker(nav, { title, items, selected, onSelect })`
- Pushes screen with section header (UPPERCASE) + option list
- Blue checkmark `✓` on selected item
- Tap → update checkmark + haptic `selectionChanged()` + 150ms delay → auto-pop
- AbortController for event delegation cleanup
### ios-navbar.js
- Left button (Cancel, blue text), center title (bold), right button (Done, bold blue)
- Both buttons: text-style, `opacity: 0.3` on press
- Sticky at top of pushed screen
- Separator at bottom
### ios-skeleton.js
- Shimmer animation matching 3-section layout
- Gray rectangles with moving gradient, 1.5s loop
- Dark mode variant
### ios-toast.js
- Semi-transparent pill with `backdrop-filter: blur(20px)`
- Top of screen, below safe area
- Slide-down + fade-in animation
- Auto-hide after duration (default 2s)
- `role="status"` for accessibility
### ios-section.js
- Helper: creates `section-header` + `ios-section` container + error slot
- `showError(msg)` / `clearError()` on the section level (not per-field)
- Error text: 13px red, below section
## 5. Screens
### edit.js (Main Form — rewritten)
Three sections built with ios-section helper:
**Section 1 "PERSONAL INFO":**
- 4 ios-input-cells: name, age, height, weight
- Each with colored icon square
- On blur: `validateField()` from validation.js → section error display
- On input in invalid field: re-validate → clear error if fixed
**Section 2 "DETAILS":**
- 4 ios-cells with chevron: city, blood_type, children_count, cesarean_count
- Each with colored icon square
- Tap → `pushPicker(nav, { title, items, selected, onSelect })` from i18n.js data
- On select: update cell value text + form state
**Section 3 "PHONES":**
- Phone rows: ios-cells with phone icon, star (if primary), flag, number, T/W badges, chevron
- Tap row → push phone-edit screen
- "Add Phone" button: plus-circle icon + tint text
- Phone count footer: "N of 5 phones"
- Uses phone-manager.js for state (unchanged)
**Validation:** `validate()` checks all text fields, shows section-level errors, focuses first invalid + `scrollIntoView({ block: "center" })` + haptic error.
**Dirty tracking:** `isDirty()` checks form-tracker + phone-manager.
**Form data:** `getFormData()` returns fields + phones payload.
### phone-edit.js (Phone Edit/Add — new push screen)
Pushed from Main → Phones section.
**Navbar:** Cancel (left) + "Edit Phone"/"New Phone" (center) + Done (right, bold)
**Sections:**
1. Country cell (flag + dial code + chevron) → tap pushes nested picker (depth 3)
2. Phone number input cell (inputmode="tel", em dash placeholder)
3. Telegram toggle + username input (appears when toggle ON, `@` prefix)
4. WhatsApp toggle
5. Edit mode only: "Make Primary" (tint text button) — hidden if already primary
6. Edit mode only: "Delete Phone" (destructive text button, centered) → `tg.showConfirm()` → delete
**Done button:** validates phone number + username → saves via phone-manager → pops back
**Cancel button:** pops back without saving
### load-error.js (Load Error — simplified)
- Centered icon + error text + retry button (text-style)
- Same as current but with iOS styling
### success-overlay.js (Success — simplified)
- Green checkmark + "Saved" text
- 0.5s → `tg.close()`
## 6. app.js (Boot — rewritten)
1. `tg.ready()` → `tg.expand()` → `tg.disableVerticalSwipes()` (version check)
2. Set `data-theme` from `tg.colorScheme`, listen `themeChanged`
3. Create nav stack: `createNavStack(document.getElementById("app"))`
4. Push main screen with skeleton → fetch API
5. Success: render edit.js form
6. Error: 401/403/404 → alert + close. Network → load-error with retry
7. MainButton: hidden until `isDirty()`. Show on input/change (event delegation). Click → validate → save
8. Save: disable form + showProgress → API → success overlay → close. Error → toast + re-enable
9. BackButton: managed by nav stack. Root level → `tg.close()`
10. Haptic: integrated in each component per skill mapping
## 7. Tests
### Existing tests (unchanged): 121 tests
All validation, phone-manager, form-tracker, API, i18n tests continue working.
### New tests needed
- nav.js: push/pop stack management, BackButton show/hide, scroll save/restore
- ios-picker.js: selection callback, auto-pop
- phone-edit.js: validate + save, cancel without save, delete with confirm
- icons.js: all fields have icon config
### Test approach
- Unit tests with node:test (same as W1-W4)
- Mock Telegram SDK (HapticFeedback, BackButton, MainButton)
- DOM testing via jsdom or manual DOM construction
## 8. File structure after redesign
```
webapp/
├── index.html                   # Updated: Inter font link, single ios.css
├── app.js                       # Rewritten: nav stack boot
├── css/
│   └── ios.css                  # NEW: single CSS file, full iOS token system
├── src/
│   ├── nav.js                   # NEW: createNavStack — push/pop/BackButton/edge swipe
│   ├── config.js                # UNCHANGED
│   ├── mock.js                  # UNCHANGED
│   ├── i18n.js                  # UNCHANGED
│   ├── validation.js            # UNCHANGED
│   ├── form-tracker.js          # UNCHANGED
│   ├── phone-validation.js      # UNCHANGED
│   ├── phone-manager.js         # UNCHANGED
│   ├── api/
│   │   ├── client.js            # UNCHANGED
│   │   └── form.js              # UNCHANGED
│   ├── ui/
│   │   ├── icons.js             # NEW: SVG paths + colors per field
│   │   ├── screens/
│   │   │   ├── edit.js          # REWRITTEN: 3 sections with iOS components
│   │   │   ├── phone-edit.js    # NEW: push screen for phone add/edit
│   │   │   ├── load-error.js    # REWRITTEN: iOS styling
│   │   │   └── success-overlay.js # REWRITTEN: iOS styling
│   │   └── components/
│   │       ├── ios-cell.js      # NEW: base cell (label + value + icon + chevron)
│   │       ├── ios-input-cell.js # NEW: inline input cell
│   │       ├── ios-toggle.js    # NEW: 51x31 toggle with squeeze
│   │       ├── ios-picker.js    # NEW: drill-down picker push screen
│   │       ├── ios-navbar.js    # NEW: Cancel/Title/Done bar
│   │       ├── ios-section.js   # NEW: section + header + error helper
│   │       ├── ios-skeleton.js  # NEW: shimmer skeleton
│   │       └── ios-toast.js     # NEW: backdrop-blur toast
│   └── utils/
│       ├── dom.js               # UNCHANGED
│       └── phone.js             # UNCHANGED
└── tests/                       # Existing 121 tests + new component tests
```
## 9. Deleted files
- `css/base.css`, `css/form.css`, `css/phone.css`, `css/skeleton.css`, `css/states.css`
- `src/ui/components/field.js`, `select-field.js`, `phone-list.js`, `phone-sheet.js`, `toggle-row.js`, `skeleton.js`, `toast.js`
- `src/ui/screens/edit-phones.js`
## 10. Rules to update after implementation
- `.claude/rules/webapp.md` — update project structure, replace rule #12 (native `<select>`) with drill-down picker rule, add nav.js, icons.js
- `docs/webapp/edit-form.md` — update visual design section (grouped table specs, drill-down pickers, push navigation, SVG icons)
- `webapp/PROGRESS.md` — add W5 entry
