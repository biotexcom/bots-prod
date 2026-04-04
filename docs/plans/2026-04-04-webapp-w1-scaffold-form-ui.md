# W1: Scaffold + Form UI — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the edit form HTML/CSS/JS scaffold with mock data — form visible in browser, no API calls, no validation logic.

**Architecture:** Single-page Telegram Mini App using vanilla JS + ESM modules. Component factory pattern (`{ el, destroy }`). Reactive Proxy-based state. CSS with Telegram `var(--tg-theme-*)` variables. 2-section iOS-style grouped form + phone bottom sheet.

**Tech Stack:** Vanilla JS (ES2022), CSS3, Telegram WebApp SDK, Biome linter, `node:test` for unit tests.

---

## File Map

```
webapp/
├── index.html                    # Entry point — loads SDK + app.js
├── app.js                        # Boot: tg.ready(), expand(), mount edit screen
├── src/
│   ├── config.js                 # API_URL, DEBUG flag, IS_DEV detection
│   ├── mock.js                   # Hardcoded mock contact data for W1
│   ├── i18n.js                   # Bilingual labels/placeholders (ru/uz)
│   ├── ui/
│   │   ├── screens/
│   │   │   └── edit.js           # Edit form screen (mounts sections + phones)
│   │   └── components/
│   │       ├── field.js          # Text input field (label + input + error)
│   │       ├── select-field.js   # Native <select> wrapper (label + select + chevron)
│   │       ├── phone-list.js     # Phone list section (rows + add button)
│   │       ├── phone-sheet.js    # Bottom sheet for phone edit/add
│   │       ├── skeleton.js       # Shimmer loading skeleton
│   │       └── toast.js          # Error toast component
│   └── utils/
│       └── dom.js                # createElement helper, class toggle
├── css/
│   ├── base.css                  # Reset, theme vars, typography, safe areas
│   ├── form.css                  # Grouped sections, field rows, input styles
│   ├── phone.css                 # Phone list + bottom sheet styles
│   └── skeleton.css              # Shimmer animation
└── tests/
    ├── mock.test.js              # Mock data structure tests
    └── i18n.test.js              # i18n key coverage tests
```

---

## Skill Rules Summary (applied in this plan)

- **webapp-architecture:** `{ el, destroy }` component pattern, AbortController cleanup, <200 lines/file
- **webapp-styles:** `var(--tg-theme-*)` only, `var(--tg-viewport-stable-height)` not `100vh`, `var(--tg-safe-area-inset-*)` not `env()`, no `position: fixed` for bottom elements
- **vanilla-js-modern:** `const`/`let` only, event delegation, `structuredClone()` for deep copy, no `localStorage`
- **telegram-webapp:** `tg.ready()` → `tg.expand()` → `disableVerticalSwipes()` lifecycle order, named `onClick` functions
- **mobile-form-ux:** `inputmode="numeric"` not `type="number"`, 44px touch targets, 16px font on inputs, `enterkeyhint`, `<form novalidate>`, native `<select>`
- **js-performance:** batch DOM via `DocumentFragment`, event delegation, only animate `transform`/`opacity`, passive scroll listeners
- **frontend-design:** Telegram theme vars for colors, iOS-style grouped tables, consistent spacing system

---

### Task 1: HTML entry point + CSS reset

**Files:**
- Create: `webapp/index.html`
- Create: `webapp/css/base.css`

- [ ] **Step 1: Create index.html**

```html
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>Edit Contact</title>
  <link rel="stylesheet" href="css/base.css">
  <link rel="stylesheet" href="css/form.css">
  <link rel="stylesheet" href="css/phone.css">
  <link rel="stylesheet" href="css/skeleton.css">
  <script src="https://telegram.org/js/telegram-web-app.js"></script>
  <script type="module" src="app.js"></script>
</head>
<body>
  <div id="app"></div>
</body>
</html>
```

- [ ] **Step 2: Create base.css with Telegram theme vars + reset**

```css
/* webapp/css/base.css */

/* Reset */
*, *::before, *::after {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

/* Telegram theme variables with fallbacks */
:root {
  --bg: var(--tg-theme-secondary-bg-color, #efeff3);
  --section-bg: var(--tg-theme-section-bg-color, #ffffff);
  --text: var(--tg-theme-text-color, #000000);
  --hint: var(--tg-theme-hint-color, #8e8e93);
  --link: var(--tg-theme-link-color, #007aff);
  --btn-bg: var(--tg-theme-button-color, #007aff);
  --btn-text: var(--tg-theme-button-text-color, #ffffff);
  --separator: var(--tg-theme-section-separator-color, #c6c6c8);
  --destructive: var(--tg-theme-destructive-text-color, #ff3b30);
  --header-bg: var(--tg-theme-header-bg-color, #f8f8f8);

  /* Spacing system (4px base) */
  --space-xs: 4px;
  --space-sm: 8px;
  --space-md: 16px;
  --space-lg: 24px;
  --space-xl: 32px;

  /* Radius */
  --radius-group: 12px;
  --radius-input: 10px;
  --radius-sheet: 16px;
  --radius-badge: 5px;
  --radius-toast: 12px;
}

html {
  height: var(--tg-viewport-stable-height, 100vh);
  overflow: hidden;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, sans-serif;
  font-size: 15px;
  line-height: 1.4;
  color: var(--text);
  background: var(--bg);
  height: var(--tg-viewport-stable-height, 100vh);
  overflow-y: auto;
  overscroll-behavior-y: contain;
  -webkit-overflow-scrolling: touch;
  padding-top: var(--tg-content-safe-area-inset-top, 0px);
  padding-bottom: var(--tg-safe-area-inset-bottom, 0px);
}

/* Typography */
input, select, textarea, button {
  font-family: inherit;
  font-size: 16px;
}

/* Prevent iOS zoom on focus */
input, select, textarea {
  font-size: 16px;
}

/* Remove default button styles */
button {
  border: none;
  cursor: pointer;
  background: none;
}

/* Hide number spinners */
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
```

- [ ] **Step 3: Create empty placeholder CSS files**

Create `webapp/css/form.css`, `webapp/css/phone.css`, `webapp/css/skeleton.css` — each with a single comment `/* W1 */` so index.html doesn't 404.

- [ ] **Step 4: Verify HTML opens in browser**

Run: `cd webapp && python3 -m http.server 8080 &`
Open `http://localhost:8080` — should show blank page with Telegram theme background (grey fallback).

- [ ] **Step 5: Commit**

```bash
git add webapp/index.html webapp/css/
git commit -m "feat(webapp): W1 HTML entry point + CSS reset with Telegram theme vars"
```

---

### Task 2: Config, mock data, i18n

**Files:**
- Create: `webapp/src/config.js`
- Create: `webapp/src/mock.js`
- Create: `webapp/src/i18n.js`
- Create: `webapp/tests/mock.test.js`
- Create: `webapp/tests/i18n.test.js`

- [ ] **Step 1: Write mock data test**

```javascript
// webapp/tests/mock.test.js
// @ts-check
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { MOCK_CONTACT } from "../src/mock.js";

describe("MOCK_CONTACT", () => {
  it("has all 8 fields", () => {
    const fields = ["name", "city", "age", "height", "weight", "children_count", "cesarean_count", "blood_type"];
    for (const field of fields) {
      assert.ok(field in MOCK_CONTACT, `missing field: ${field}`);
    }
  });

  it("has phones array with at least one phone", () => {
    assert.ok(Array.isArray(MOCK_CONTACT.phones));
    assert.ok(MOCK_CONTACT.phones.length >= 1);
  });

  it("has exactly one primary phone", () => {
    const primaries = MOCK_CONTACT.phones.filter((p) => p.is_primary);
    assert.equal(primaries.length, 1);
  });

  it("each phone has required fields", () => {
    const required = ["id", "phone", "country_code", "is_primary", "has_telegram", "telegram_username", "has_whatsapp"];
    for (const phone of MOCK_CONTACT.phones) {
      for (const field of required) {
        assert.ok(field in phone, `phone missing field: ${field}`);
      }
    }
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd webapp && node --test tests/mock.test.js`
Expected: FAIL — `MOCK_CONTACT` not found.

- [ ] **Step 3: Create config.js**

```javascript
// webapp/src/config.js
// @ts-check

const tg = window.Telegram?.WebApp;

/** @type {boolean} */
export const IS_DEV = !tg || tg.platform === "unknown" || location.hostname === "localhost";

/** @type {string} */
export const API_URL = IS_DEV ? "http://localhost:8000/api/webapp" : "/api/webapp";
```

- [ ] **Step 4: Create mock.js**

```javascript
// webapp/src/mock.js
// @ts-check

/**
 * Mock contact data for W1 visual development.
 * Matches FormResponse schema from call_bot/api/routes/webapp/schemas.py.
 * @type {{
 *   name: string | null,
 *   city: string | null,
 *   age: number | null,
 *   height: number | null,
 *   weight: number | null,
 *   children_count: number | null,
 *   cesarean_count: number | null,
 *   blood_type: string | null,
 *   phones: Array<{
 *     id: number,
 *     phone: string,
 *     country_code: string,
 *     is_primary: boolean,
 *     has_telegram: boolean,
 *     telegram_username: string | null,
 *     has_whatsapp: boolean
 *   }>
 * }}
 */
export const MOCK_CONTACT = {
  name: "Мухаббатхон Абдурахманова",
  city: "Ташкент",
  age: 28,
  height: 165,
  weight: 55,
  children_count: 2,
  cesarean_count: 0,
  blood_type: "II+",
  phones: [
    {
      id: 1,
      phone: "+998901234567",
      country_code: "UZ",
      is_primary: true,
      has_telegram: true,
      telegram_username: "muhabbatxon",
      has_whatsapp: true,
    },
    {
      id: 2,
      phone: "+998917654321",
      country_code: "UZ",
      is_primary: false,
      has_telegram: false,
      telegram_username: null,
      has_whatsapp: true,
    },
  ],
};
```

- [ ] **Step 5: Run mock test to verify it passes**

Run: `cd webapp && node --test tests/mock.test.js`
Expected: PASS — all 4 tests.

- [ ] **Step 6: Write i18n test**

```javascript
// webapp/tests/i18n.test.js
// @ts-check
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { t, LABELS, PLACEHOLDERS, CITIES_RU, CITIES_UZ, BLOOD_TYPES, ERRORS } from "../src/i18n.js";

describe("i18n", () => {
  it("t() returns ru by default", () => {
    assert.equal(t("Имя", "Ism"), "Имя");
  });

  it("LABELS has all 8 field keys", () => {
    const keys = ["name", "city", "age", "height", "weight", "children_count", "cesarean_count", "blood_type"];
    for (const key of keys) {
      assert.ok(key in LABELS, `missing label: ${key}`);
      assert.ok(LABELS[key].ru, `missing ru label for: ${key}`);
      assert.ok(LABELS[key].uz, `missing uz label for: ${key}`);
    }
  });

  it("CITIES_RU has 14 entries", () => {
    assert.equal(CITIES_RU.length, 14);
  });

  it("CITIES_UZ has 14 entries", () => {
    assert.equal(CITIES_UZ.length, 14);
  });

  it("BLOOD_TYPES has 9 entries", () => {
    assert.equal(BLOOD_TYPES.length, 9);
  });

  it("PLACEHOLDERS has entries for text fields", () => {
    for (const key of ["name", "age", "height", "weight"]) {
      assert.ok(key in PLACEHOLDERS, `missing placeholder: ${key}`);
    }
  });

  it("ERRORS has bilingual messages for all validation rules", () => {
    const keys = [
      "name_too_short", "name_too_long", "name_forbidden_chars",
      "name_mixed_alphabets", "name_too_many_words",
      "age_range", "height_range", "weight_range", "not_integer",
    ];
    for (const key of keys) {
      assert.ok(key in ERRORS, `missing error: ${key}`);
      assert.ok(ERRORS[key].ru, `missing ru error for: ${key}`);
      assert.ok(ERRORS[key].uz, `missing uz error for: ${key}`);
    }
  });
});
```

- [ ] **Step 7: Run i18n test to verify it fails**

Run: `cd webapp && node --test tests/i18n.test.js`
Expected: FAIL — module not found.

- [ ] **Step 8: Create i18n.js**

```javascript
// webapp/src/i18n.js
// @ts-check

const tg = window.Telegram?.WebApp;

/** @returns {"ru" | "uz"} */
function detectLang() {
  const code = tg?.initDataUnsafe?.user?.language_code ?? "ru";
  return code === "uz" ? "uz" : "ru";
}

/** @type {"ru" | "uz"} */
let currentLang = "ru";

/** Initialize language from Telegram SDK. Call after tg.ready(). */
export function initLang() {
  currentLang = detectLang();
}

/** @returns {"ru" | "uz"} */
export function getLang() {
  return currentLang;
}

/**
 * Return text for current language.
 * @param {string} ru
 * @param {string} uz
 * @returns {string}
 */
export function t(ru, uz) {
  return currentLang === "uz" ? uz : ru;
}

/** Field labels. */
export const LABELS = {
  name: { ru: "Имя", uz: "Ism" },
  city: { ru: "Город", uz: "Shahar" },
  age: { ru: "Возраст", uz: "Yosh" },
  height: { ru: "Рост", uz: "Bo'y" },
  weight: { ru: "Вес", uz: "Vazn" },
  children_count: { ru: "Детей", uz: "Bolalar" },
  cesarean_count: { ru: "Кесарево", uz: "Kesarevo" },
  blood_type: { ru: "Группа крови", uz: "Qon guruhi" },
};

/** Input placeholders. */
export const PLACEHOLDERS = {
  name: { ru: "Введите имя", uz: "Ismni kiriting" },
  age: { ru: "0–100", uz: "0–100" },
  height: { ru: "см", uz: "sm" },
  weight: { ru: "кг", uz: "kg" },
};

/** Field emoji icons (language-independent). */
export const FIELD_ICONS = {
  name: "👤",
  city: "🏙",
  age: "🎂",
  height: "📏",
  weight: "⚖️",
  children_count: "👶",
  cesarean_count: "🏥",
  blood_type: "🩸",
};

/** City options — Russian (stored in DB). */
export const CITIES_RU = [
  "Ташкент", "Андижанская", "Бухарская", "Джизакская", "Кашкадарьинская",
  "Навоийская", "Наманганская", "Самаркандская", "Сурхандарьинская",
  "Сырдарьинская", "Ташкентская", "Ферганская", "Хорезмская", "Каракалпакстан",
];

/** City options — Uzbek (display). */
export const CITIES_UZ = [
  "Toshkent", "Andijon", "Buxoro", "Jizzax", "Qashqadaryo",
  "Navoiy", "Namangan", "Samarqand", "Surxondaryo",
  "Sirdaryo", "Toshkent v.", "Farg'ona", "Xorazm", "Qoraqalpog'iston",
];

/** Blood type options (same in both languages except last). */
export const BLOOD_TYPES = ["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-", "Не знаю"];

/** Blood type display for Uzbek. */
export const BLOOD_TYPE_DISPLAY_UZ = { "Не знаю": "Bilmayman" };

/** Validation error messages (used in W2, defined here for completeness). */
export const ERRORS = {
  name_too_short: { ru: "Минимум 3 символа", uz: "Kamida 3 belgi" },
  name_too_long: { ru: "Максимум 100 символов", uz: "Ko'pi bilan 100 belgi" },
  name_forbidden_chars: { ru: "Только буквы", uz: "Faqat harflar" },
  name_mixed_alphabets: { ru: "Не смешивайте алфавиты", uz: "Alifbolarni aralashtirmang" },
  name_too_many_words: { ru: "Максимум 3 слова", uz: "Ko'pi bilan 3 so'z" },
  age_range: { ru: "От 0 до 100", uz: "0 dan 100 gacha" },
  height_range: { ru: "От 0 до 250", uz: "0 dan 250 gacha" },
  weight_range: { ru: "От 0 до 200", uz: "0 dan 200 gacha" },
  not_integer: { ru: "Введите число", uz: "Raqam kiriting" },
};

/** Country codes for phone dropdown. */
export const COUNTRY_CODES = [
  { code: "UZ", dial: "+998", flag: "🇺🇿" },
  { code: "KZ", dial: "+7", flag: "🇰🇿" },
  { code: "UA", dial: "+380", flag: "🇺🇦" },
  { code: "MD", dial: "+373", flag: "🇲🇩" },
  { code: "RU", dial: "+7", flag: "🇷🇺" },
  { code: "TR", dial: "+90", flag: "🇹🇷" },
  { code: "KG", dial: "+996", flag: "🇰🇬" },
];
```

- [ ] **Step 9: Run i18n test to verify it passes**

Run: `cd webapp && node --test tests/i18n.test.js`
Expected: PASS — all 6 tests.

- [ ] **Step 10: Commit**

```bash
git add webapp/src/config.js webapp/src/mock.js webapp/src/i18n.js webapp/tests/
git commit -m "feat(webapp): W1 config, mock data, i18n with bilingual labels"
```

---

### Task 3: DOM helpers + field component

**Files:**
- Create: `webapp/src/utils/dom.js`
- Create: `webapp/src/ui/components/field.js`

- [ ] **Step 1: Create dom.js utility**

```javascript
// webapp/src/utils/dom.js
// @ts-check

/**
 * Create an element with class and optional text.
 * @param {string} tag
 * @param {string} [className]
 * @param {string} [text]
 * @returns {HTMLElement}
 */
export function el(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
}
```

- [ ] **Step 2: Create field.js — text input component**

```javascript
// webapp/src/ui/components/field.js
// @ts-check
import { el } from "../../utils/dom.js";
import { FIELD_ICONS, LABELS, PLACEHOLDERS, getLang } from "../../i18n.js";

/**
 * Create a text input field row for grouped form.
 * @param {string} name — field key (e.g. "name", "age")
 * @param {string | number | null} value — initial value
 * @param {{ inputmode?: string, enterkeyhint?: string }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void, input: HTMLInputElement }}
 */
export function createField(name, value, opts = {}) {
  const controller = new AbortController();
  const lang = getLang();

  const row = el("div", "field-row");
  row.dataset.field = name;

  // Icon
  const icon = el("span", "field-icon");
  icon.textContent = FIELD_ICONS[name] ?? "";
  row.appendChild(icon);

  // Label
  const label = el("span", "field-label");
  label.textContent = LABELS[name]?.[lang] ?? name;
  row.appendChild(label);

  // Input
  const input = /** @type {HTMLInputElement} */ (document.createElement("input"));
  input.className = "field-input";
  input.name = name;
  input.value = value != null ? String(value) : "";
  input.autocomplete = "off";

  const ph = PLACEHOLDERS[name];
  if (ph) input.placeholder = ph[lang] ?? "";
  if (opts.inputmode) input.inputMode = opts.inputmode;
  if (opts.enterkeyhint) input.enterKeyHint = opts.enterkeyhint;

  row.appendChild(input);

  // Error slot (hidden by default, used in W2)
  const errorEl = el("div", "field-error");
  errorEl.hidden = true;

  const wrapper = el("div", "field-wrapper");
  wrapper.appendChild(row);
  wrapper.appendChild(errorEl);

  return {
    el: wrapper,
    input,
    destroy() {
      controller.abort();
    },
  };
}
```

- [ ] **Step 3: Commit**

```bash
git add webapp/src/utils/dom.js webapp/src/ui/components/field.js
git commit -m "feat(webapp): W1 dom helpers + text input field component"
```

---

### Task 4: Select field component

**Files:**
- Create: `webapp/src/ui/components/select-field.js`

- [ ] **Step 1: Create select-field.js — native select wrapper**

```javascript
// webapp/src/ui/components/select-field.js
// @ts-check
import { el } from "../../utils/dom.js";
import { FIELD_ICONS, LABELS, getLang, t } from "../../i18n.js";

/**
 * @typedef {{ value: string, label: string }} SelectOption
 */

/**
 * Create a native <select> field row for grouped form.
 * @param {string} name — field key
 * @param {string | number | null} value — initial selected value
 * @param {SelectOption[]} options — dropdown options
 * @param {{ enterkeyhint?: string }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void, select: HTMLSelectElement }}
 */
export function createSelectField(name, value, options, opts = {}) {
  const controller = new AbortController();
  const lang = getLang();

  const row = el("div", "field-row");
  row.dataset.field = name;

  // Icon
  const icon = el("span", "field-icon");
  icon.textContent = FIELD_ICONS[name] ?? "";
  row.appendChild(icon);

  // Label
  const label = el("span", "field-label");
  label.textContent = LABELS[name]?.[lang] ?? name;
  row.appendChild(label);

  // Select wrapper (for chevron styling)
  const selectWrap = el("div", "select-wrap");

  const select = /** @type {HTMLSelectElement} */ (document.createElement("select"));
  select.className = "field-select";
  select.name = name;

  // Placeholder option
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = t("Не выбрано", "Tanlanmagan");
  placeholder.disabled = true;
  if (value == null) placeholder.selected = true;
  select.appendChild(placeholder);

  // Options
  for (const opt of options) {
    const optEl = document.createElement("option");
    optEl.value = opt.value;
    optEl.textContent = opt.label;
    if (String(value) === opt.value) optEl.selected = true;
    select.appendChild(optEl);
  }

  selectWrap.appendChild(select);
  row.appendChild(selectWrap);

  return {
    el: row,
    select,
    destroy() {
      controller.abort();
    },
  };
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/src/ui/components/select-field.js
git commit -m "feat(webapp): W1 native select field component"
```

---

### Task 5: Form CSS (grouped sections + field styles)

**Files:**
- Modify: `webapp/css/form.css`

- [ ] **Step 1: Write form.css**

```css
/* webapp/css/form.css — iOS-style grouped form */

.form-body {
  padding: var(--space-md);
  padding-bottom: calc(var(--space-xl) + var(--tg-safe-area-inset-bottom, 0px));
}

/* Section label */
.section-label {
  font-size: 13px;
  font-weight: 400;
  color: var(--hint);
  text-transform: uppercase;
  letter-spacing: 0.02em;
  padding: 0 var(--space-md) 6px;
  margin-top: var(--space-lg);
}

.section-label:first-child {
  margin-top: var(--space-sm);
}

/* Grouped container */
.group {
  background: var(--section-bg);
  border-radius: var(--radius-group);
  overflow: hidden;
}

/* Field row */
.field-row {
  display: flex;
  align-items: center;
  padding: 11px var(--space-md);
  min-height: 44px;
  position: relative;
}

/* Hairline divider (inset from left) */
.field-row + .field-row::before,
.field-wrapper + .field-wrapper .field-row::before {
  content: "";
  position: absolute;
  top: 0;
  left: var(--space-md);
  right: 0;
  height: 0.5px;
  background: var(--separator);
}

/* Field wrapper (row + error) — for divider to work across wrappers */
.field-wrapper {
  position: relative;
}

.field-wrapper + .field-wrapper::before {
  content: "";
  position: absolute;
  top: 0;
  left: var(--space-md);
  right: 0;
  height: 0.5px;
  background: var(--separator);
}

.field-icon {
  font-size: 17px;
  width: 28px;
  flex-shrink: 0;
  text-align: center;
}

.field-label {
  font-size: 15px;
  color: var(--hint);
  width: 90px;
  flex-shrink: 0;
}

/* Text input */
.field-input {
  font-size: 16px;
  color: var(--text);
  background: transparent;
  border: none;
  outline: none;
  flex: 1;
  text-align: right;
  padding: 0;
  min-width: 0;
}

.field-input::placeholder {
  color: var(--hint);
  opacity: 0.5;
}

/* Select wrapper */
.select-wrap {
  flex: 1;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  position: relative;
}

.field-select {
  font-size: 16px;
  color: var(--text);
  background: transparent;
  border: none;
  outline: none;
  appearance: none;
  -webkit-appearance: none;
  padding-right: 18px;
  text-align: right;
  direction: rtl;
  cursor: pointer;
}

/* Chevron after select */
.select-wrap::after {
  content: "›";
  color: var(--hint);
  font-size: 16px;
  position: absolute;
  right: 0;
  pointer-events: none;
}

/* Validation error (hidden by default) */
.field-error {
  font-size: 13px;
  color: var(--destructive);
  padding: 2px var(--space-md) 6px 54px;
}

/* Disabled state (saving) */
.form-disabled {
  opacity: 0.5;
  pointer-events: none;
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/css/form.css
git commit -m "feat(webapp): W1 grouped form CSS with Telegram theme vars"
```

---

### Task 6: Phone list + bottom sheet CSS

**Files:**
- Modify: `webapp/css/phone.css`

- [ ] **Step 1: Write phone.css**

```css
/* webapp/css/phone.css — phone list + bottom sheet */

/* Phone row in list */
.phone-row {
  display: flex;
  align-items: center;
  padding: 11px var(--space-md);
  min-height: 44px;
  position: relative;
}

.phone-row + .phone-row::before {
  content: "";
  position: absolute;
  top: 0;
  left: var(--space-md);
  right: 0;
  height: 0.5px;
  background: var(--separator);
}

.phone-primary {
  color: #ffd60a;
  font-size: 14px;
  margin-right: 6px;
  width: 20px;
  flex-shrink: 0;
}

.phone-primary-spacer {
  width: 20px;
  flex-shrink: 0;
}

.phone-flag {
  font-size: 18px;
  margin-right: var(--space-sm);
}

.phone-number {
  font-size: 15px;
  color: var(--text);
  flex: 1;
  font-variant-numeric: tabular-nums;
}

.phone-badges {
  display: flex;
  gap: 6px;
}

.phone-badge {
  width: 22px;
  height: 22px;
  border-radius: var(--radius-badge);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: #fff;
}

.phone-badge-tg { background: #2aabee; }
.phone-badge-wa { background: #25d366; }

/* Add phone button */
.phone-add {
  padding: 11px var(--space-md);
  min-height: 44px;
  display: flex;
  align-items: center;
  color: var(--link);
  font-size: 15px;
  position: relative;
  cursor: pointer;
}

.phone-add::before {
  content: "";
  position: absolute;
  top: 0;
  left: var(--space-md);
  right: 0;
  height: 0.5px;
  background: var(--separator);
}

/* Bottom sheet overlay */
.sheet-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  z-index: 100;
  opacity: 0;
  transition: opacity 0.25s ease;
  pointer-events: none;
}

.sheet-overlay.active {
  opacity: 1;
  pointer-events: auto;
}

/* Bottom sheet */
.sheet {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 101;
  background: var(--section-bg);
  border-radius: var(--radius-sheet) var(--radius-sheet) 0 0;
  padding: 12px var(--space-md) calc(var(--space-xl) + var(--tg-safe-area-inset-bottom, 0px));
  transform: translateY(100%);
  transition: transform 0.3s cubic-bezier(0.32, 0.72, 0, 1);
}

.sheet.active {
  transform: translateY(0);
}

.sheet-handle {
  width: 36px;
  height: 5px;
  background: var(--separator);
  border-radius: 3px;
  margin: 0 auto 14px;
}

.sheet-title {
  text-align: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: var(--space-md);
}

/* Sheet fields */
.sheet-field {
  display: flex;
  align-items: center;
  padding: 11px 0;
  min-height: 44px;
}

.sheet-field + .sheet-field {
  border-top: 0.5px solid var(--separator);
}

.sheet-field-label {
  font-size: 15px;
  color: var(--hint);
  width: 100px;
  flex-shrink: 0;
}

.sheet-field-value {
  font-size: 15px;
  color: var(--text);
  flex: 1;
  text-align: right;
}

.sheet-input {
  font-size: 16px;
  color: var(--text);
  background: var(--bg);
  border: none;
  border-radius: var(--radius-input);
  padding: 10px 14px;
  flex: 1;
  outline: none;
  min-width: 0;
}

.sheet-input::placeholder {
  color: var(--hint);
  opacity: 0.5;
}

/* Toggle */
.toggle-row {
  display: flex;
  align-items: center;
  padding: 11px 0;
  min-height: 44px;
}

.toggle-row + .toggle-row,
.sheet-field + .toggle-row,
.toggle-row + .sheet-field,
.toggle-row + .username-row {
  border-top: 0.5px solid var(--separator);
}

.toggle-icon {
  margin-right: 10px;
}

.toggle-label {
  font-size: 15px;
  color: var(--text);
  flex: 1;
}

.toggle-switch {
  width: 44px;
  height: 26px;
  border-radius: 13px;
  position: relative;
  cursor: pointer;
  transition: background 0.2s;
  flex-shrink: 0;
  border: none;
  padding: 0;
}

.toggle-switch[aria-checked="true"] {
  background: #34c759;
}

.toggle-switch[aria-checked="false"] {
  background: var(--separator);
}

.toggle-knob {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #fff;
  position: absolute;
  top: 2px;
  transition: left 0.2s;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
}

.toggle-switch[aria-checked="true"] .toggle-knob { left: 20px; }
.toggle-switch[aria-checked="false"] .toggle-knob { left: 2px; }

/* Username field (appears when Telegram toggle ON) */
.username-row {
  display: flex;
  align-items: center;
  padding: 8px 0 11px;
  border-top: 0.5px solid var(--separator);
}

.username-field {
  display: flex;
  align-items: center;
  background: var(--bg);
  border-radius: var(--radius-input);
  flex: 1;
}

.username-prefix {
  color: var(--hint);
  font-size: 15px;
  padding-left: 14px;
  user-select: none;
}

.username-input {
  font-size: 16px;
  color: var(--text);
  background: transparent;
  border: none;
  padding: 10px 14px 10px 2px;
  flex: 1;
  outline: none;
  min-width: 0;
}

.username-input::placeholder {
  color: var(--hint);
  opacity: 0.5;
}

/* Country select in sheet */
.sheet-country-select {
  font-size: 16px;
  color: var(--text);
  background: var(--bg);
  border: none;
  border-radius: var(--radius-input);
  padding: 10px 14px;
  flex: 1;
  outline: none;
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
  text-align: right;
}

/* Sheet action buttons */
.sheet-actions {
  display: flex;
  gap: var(--space-sm);
  margin-top: 14px;
}

.sheet-btn {
  flex: 1;
  padding: 12px;
  border-radius: var(--radius-toast);
  font-size: 15px;
  font-weight: 500;
  text-align: center;
}

.sheet-btn-primary {
  background: var(--btn-bg);
  color: var(--btn-text);
}

.sheet-btn-danger {
  background: rgba(255, 59, 48, 0.12);
  color: var(--destructive);
}

.sheet-btn-cancel {
  background: var(--bg);
  color: var(--text);
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/css/phone.css
git commit -m "feat(webapp): W1 phone list + bottom sheet CSS"
```

---

### Task 7: Shimmer skeleton CSS + component

**Files:**
- Modify: `webapp/css/skeleton.css`
- Create: `webapp/src/ui/components/skeleton.js`

- [ ] **Step 1: Write skeleton.css**

```css
/* webapp/css/skeleton.css — shimmer loading animation */

.skeleton-group {
  background: var(--section-bg);
  border-radius: var(--radius-group);
  overflow: hidden;
}

.skeleton-bar {
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    var(--separator) 25%,
    var(--bg) 50%,
    var(--separator) 75%
  );
  background-size: 200% 100%;
  animation: shimmer 1.5s ease-in-out infinite;
}

.skeleton-row {
  display: flex;
  align-items: center;
  padding: 14px var(--space-md);
  gap: 10px;
}

.skeleton-row + .skeleton-row {
  border-top: 0.5px solid var(--separator);
}

.skeleton-section {
  height: 10px;
  width: 110px;
  border-radius: 5px;
  margin: var(--space-lg) 0 var(--space-sm);
  background: linear-gradient(
    90deg,
    var(--separator) 25%,
    var(--bg) 50%,
    var(--separator) 75%
  );
  background-size: 200% 100%;
  animation: shimmer 1.5s ease-in-out infinite;
}

.skeleton-section:first-child {
  margin-top: var(--space-sm);
}

@keyframes shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
```

- [ ] **Step 2: Create skeleton.js component**

```javascript
// webapp/src/ui/components/skeleton.js
// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create shimmer loading skeleton matching form layout.
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSkeleton() {
  const container = el("div", "form-body");

  // Section 1: Contact fields (simplified — 4 bars)
  const section1Label = el("div", "skeleton-section");
  container.appendChild(section1Label);

  const group1 = el("div", "skeleton-group");
  for (let i = 0; i < 4; i++) {
    const row = el("div", "skeleton-row");
    const bar1 = el("div", "skeleton-bar");
    bar1.style.width = `${60 + i * 10}px`;
    const spacer = el("div");
    spacer.style.flex = "1";
    const bar2 = el("div", "skeleton-bar");
    bar2.style.width = `${80 - i * 15}px`;
    bar2.style.marginLeft = "auto";
    row.append(bar1, spacer, bar2);
    group1.appendChild(row);
  }
  container.appendChild(group1);

  // Section 2: Phones (simplified — 2 bars)
  const section2Label = el("div", "skeleton-section");
  section2Label.style.width = "70px";
  container.appendChild(section2Label);

  const group2 = el("div", "skeleton-group");
  for (let i = 0; i < 2; i++) {
    const row = el("div", "skeleton-row");
    const bar = el("div", "skeleton-bar");
    bar.style.flex = "1";
    row.appendChild(bar);
    group2.appendChild(row);
  }
  container.appendChild(group2);

  return {
    el: container,
    destroy() {
      container.remove();
    },
  };
}
```

- [ ] **Step 3: Commit**

```bash
git add webapp/css/skeleton.css webapp/src/ui/components/skeleton.js
git commit -m "feat(webapp): W1 shimmer skeleton loading component"
```

---

### Task 8: Toast component

**Files:**
- Create: `webapp/src/ui/components/toast.js`

- [ ] **Step 1: Create toast.js**

```javascript
// webapp/src/ui/components/toast.js
// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Show an error toast that auto-hides after duration.
 * @param {string} message
 * @param {{ duration?: number }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createToast(message, opts = {}) {
  const duration = opts.duration ?? 3000;

  const toast = el("div", "toast");
  toast.textContent = message;
  toast.setAttribute("role", "alert");

  const timer = setTimeout(() => {
    toast.classList.add("toast-hide");
    toast.addEventListener("transitionend", () => toast.remove(), { once: true });
  }, duration);

  // Append toast CSS inline if not already in stylesheet
  if (!document.querySelector(".toast")) {
    const style = document.createElement("style");
    style.textContent = `
      .toast {
        position: fixed;
        bottom: 70px;
        left: var(--space-md);
        right: var(--space-md);
        background: var(--destructive);
        color: #fff;
        font-size: 14px;
        font-weight: 500;
        padding: 12px var(--space-md);
        border-radius: var(--radius-toast);
        text-align: center;
        z-index: 200;
        box-shadow: 0 4px 16px rgba(255, 59, 48, 0.3);
        transition: opacity 0.3s, transform 0.3s;
      }
      .toast-hide {
        opacity: 0;
        transform: translateY(10px);
      }
    `;
    document.head.appendChild(style);
  }

  return {
    el: toast,
    destroy() {
      clearTimeout(timer);
      toast.remove();
    },
  };
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/src/ui/components/toast.js
git commit -m "feat(webapp): W1 error toast component"
```

---

### Task 9: Phone list component

**Files:**
- Create: `webapp/src/ui/components/phone-list.js`

- [ ] **Step 1: Create phone-list.js**

```javascript
// webapp/src/ui/components/phone-list.js
// @ts-check
import { el } from "../../utils/dom.js";
import { t, COUNTRY_CODES } from "../../i18n.js";

/**
 * @typedef {{
 *   id: number,
 *   phone: string,
 *   country_code: string,
 *   is_primary: boolean,
 *   has_telegram: boolean,
 *   telegram_username: string | null,
 *   has_whatsapp: boolean
 * }} PhoneData
 */

/**
 * Format phone for display: +998901234567 → +998 90 123 45 67
 * @param {string} phone
 * @returns {string}
 */
function formatPhone(phone) {
  // Simple formatting — split after country code
  const clean = phone.replace(/\D/g, "");
  if (clean.length <= 5) return phone;
  // Best-effort: country(1-3) + groups of 2-3
  return phone.replace(/(\+\d{1,3})(\d{2})(\d{3})(\d{2})(\d{2})/, "$1 $2 $3 $4 $5");
}

/**
 * Find country entry by code.
 * @param {string} code
 */
function findCountry(code) {
  return COUNTRY_CODES.find((c) => c.code === code) ?? COUNTRY_CODES[0];
}

/**
 * Create a single phone row.
 * @param {PhoneData} phone
 * @returns {HTMLElement}
 */
function createPhoneRow(phone) {
  const row = el("div", "phone-row");
  row.dataset.phoneId = String(phone.id);

  // Primary star or spacer
  if (phone.is_primary) {
    row.appendChild(el("span", "phone-primary", "⭐"));
  } else {
    row.appendChild(el("span", "phone-primary-spacer"));
  }

  // Flag
  const country = findCountry(phone.country_code);
  row.appendChild(el("span", "phone-flag", country.flag));

  // Number
  row.appendChild(el("span", "phone-number", formatPhone(phone.phone)));

  // Badges
  const badges = el("span", "phone-badges");
  if (phone.has_telegram) {
    badges.appendChild(el("span", "phone-badge phone-badge-tg", "T"));
  }
  if (phone.has_whatsapp) {
    badges.appendChild(el("span", "phone-badge phone-badge-wa", "W"));
  }
  row.appendChild(badges);

  return row;
}

/**
 * Create phone list section.
 * @param {PhoneData[]} phones
 * @param {{ onPhoneTap?: (phone: PhoneData) => void, onAddTap?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createPhoneList(phones, callbacks = {}) {
  const controller = new AbortController();
  const container = el("div");

  const label = el("div", "section-label", t("Телефоны", "Telefonlar"));
  container.appendChild(label);

  const group = el("div", "group");

  // Phone rows
  for (const phone of phones) {
    group.appendChild(createPhoneRow(phone));
  }

  // Add button (max 5)
  if (phones.length < 5) {
    const addBtn = el("div", "phone-add", t("➕ Добавить номер", "➕ Raqam qo'shish"));
    group.appendChild(addBtn);

    addBtn.addEventListener("click", () => callbacks.onAddTap?.(), { signal: controller.signal });
  }

  container.appendChild(group);

  // Event delegation for phone row taps
  group.addEventListener(
    "click",
    (e) => {
      const row = /** @type {HTMLElement} */ (e.target).closest(".phone-row");
      if (!row) return;
      const id = Number(row.dataset.phoneId);
      const phone = phones.find((p) => p.id === id);
      if (phone) callbacks.onPhoneTap?.(phone);
    },
    { signal: controller.signal },
  );

  return {
    el: container,
    destroy() {
      controller.abort();
    },
  };
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/src/ui/components/phone-list.js
git commit -m "feat(webapp): W1 phone list component with event delegation"
```

---

### Task 10: Phone bottom sheet component

**Files:**
- Create: `webapp/src/ui/components/phone-sheet.js`

- [ ] **Step 1: Create phone-sheet.js**

```javascript
// webapp/src/ui/components/phone-sheet.js
// @ts-check
import { el } from "../../utils/dom.js";
import { t, COUNTRY_CODES } from "../../i18n.js";

/**
 * @typedef {import("./phone-list.js").PhoneData} PhoneData
 */

/**
 * Create bottom sheet for phone editing/adding.
 * @param {{ phone?: PhoneData, mode: "edit" | "add" }} opts
 * @param {{ onClose?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, overlay: HTMLElement, open: () => void, close: () => void, destroy: () => void }}
 */
export function createPhoneSheet(opts, callbacks = {}) {
  const controller = new AbortController();
  const { phone, mode } = opts;
  const isEdit = mode === "edit";

  // Overlay
  const overlay = el("div", "sheet-overlay");

  // Sheet
  const sheet = el("div", "sheet");

  // Handle
  sheet.appendChild(el("div", "sheet-handle"));

  // Title
  const title = el("div", "sheet-title");
  if (isEdit && phone) {
    title.textContent = phone.phone;
  } else {
    title.textContent = t("Новый номер", "Yangi raqam");
  }
  sheet.appendChild(title);

  // Country code field (native select)
  const countryField = el("div", "sheet-field");
  countryField.appendChild(el("span", "sheet-field-label", t("Код страны", "Mamlakat kodi")));
  const countrySelect = /** @type {HTMLSelectElement} */ (document.createElement("select"));
  countrySelect.className = "sheet-country-select";
  for (const c of COUNTRY_CODES) {
    const opt = document.createElement("option");
    opt.value = c.code;
    opt.textContent = `${c.flag} ${c.dial}`;
    if (c.code === (phone?.country_code ?? "UZ")) opt.selected = true;
    countrySelect.appendChild(opt);
  }
  countryField.appendChild(countrySelect);
  sheet.appendChild(countryField);

  // Phone number field
  const numberField = el("div", "sheet-field");
  numberField.appendChild(el("span", "sheet-field-label", t("Номер", "Raqam")));
  const numberInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  numberInput.className = "sheet-input";
  numberInput.inputMode = "tel";
  numberInput.placeholder = t("Введите номер", "Raqamni kiriting");
  if (isEdit && phone) {
    // Strip country dial code for display
    const dial = selectedCountry.dial.replace("+", "");
    numberInput.value = phone.phone.replace(`+${dial}`, "").trim();
  }
  numberField.appendChild(numberInput);
  sheet.appendChild(numberField);

  // Telegram toggle
  const tgRow = createToggleRow(
    "phone-badge phone-badge-tg",
    "T",
    "Telegram",
    phone?.has_telegram ?? false,
    controller,
  );
  sheet.appendChild(tgRow.el);

  // Username row (hidden when Telegram OFF)
  const usernameRow = el("div", "username-row");
  usernameRow.hidden = !(phone?.has_telegram ?? false);
  const usernameField = el("div", "username-field");
  usernameField.appendChild(el("span", "username-prefix", "@"));
  const usernameInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  usernameInput.className = "username-input";
  usernameInput.placeholder = "username";
  usernameInput.value = phone?.telegram_username ?? "";
  usernameField.appendChild(usernameInput);
  usernameRow.appendChild(usernameField);
  sheet.appendChild(usernameRow);

  // Toggle username visibility when Telegram toggled
  tgRow.onChange = (on) => {
    usernameRow.hidden = !on;
  };

  // WhatsApp toggle
  const waRow = createToggleRow(
    "phone-badge phone-badge-wa",
    "W",
    "WhatsApp",
    phone?.has_whatsapp ?? false,
    controller,
  );
  sheet.appendChild(waRow.el);

  // Action buttons
  const actions = el("div", "sheet-actions");
  if (isEdit) {
    const starBtn = el("button", "sheet-btn sheet-btn-primary", t("⭐ Сделать основным", "⭐ Asosiy qilish"));
    const deleteBtn = el("button", "sheet-btn sheet-btn-danger", t("Удалить", "O'chirish"));
    actions.append(starBtn, deleteBtn);
  } else {
    const cancelBtn = el("button", "sheet-btn sheet-btn-cancel", t("Отмена", "Bekor qilish"));
    const addBtn = el("button", "sheet-btn sheet-btn-primary", t("Добавить", "Qo'shish"));
    cancelBtn.addEventListener("click", () => close(), { signal: controller.signal });
    actions.append(cancelBtn, addBtn);
  }
  sheet.appendChild(actions);

  // Close on overlay tap
  overlay.addEventListener("click", () => close(), { signal: controller.signal });

  function open() {
    overlay.classList.add("active");
    sheet.classList.add("active");
    if (!isEdit) {
      // Focus number input in add mode
      requestAnimationFrame(() => numberInput.focus());
    }
  }

  function close() {
    overlay.classList.remove("active");
    sheet.classList.remove("active");
    callbacks.onClose?.();
  }

  return { el: sheet, overlay, open, close, destroy: () => controller.abort() };
}

/**
 * Create a toggle row with iOS-style switch.
 * @param {string} badgeClass
 * @param {string} badgeText
 * @param {string} label
 * @param {boolean} initial
 * @param {AbortController} controller
 * @returns {{ el: HTMLElement, onChange: ((on: boolean) => void) | null }}
 */
function createToggleRow(badgeClass, badgeText, label, initial, controller) {
  const row = el("div", "toggle-row");

  const icon = el("span", "toggle-icon");
  const badge = el("span", badgeClass, badgeText);
  badge.style.width = "28px";
  badge.style.height = "28px";
  badge.style.borderRadius = "7px";
  badge.style.fontSize = "13px";
  icon.appendChild(badge);
  row.appendChild(icon);

  row.appendChild(el("span", "toggle-label", label));

  const toggle = el("button", "toggle-switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(initial));
  const knob = el("span", "toggle-knob");
  toggle.appendChild(knob);
  row.appendChild(toggle);

  /** @type {((on: boolean) => void) | null} */
  let onChange = null;

  toggle.addEventListener(
    "click",
    () => {
      const on = toggle.getAttribute("aria-checked") === "true";
      toggle.setAttribute("aria-checked", String(!on));
      onChange?.(!on);
    },
    { signal: controller.signal },
  );

  return { el: row, set onChange(fn) { onChange = fn; }, get onChange() { return onChange; } };
}
```

- [ ] **Step 2: Commit**

```bash
git add webapp/src/ui/components/phone-sheet.js
git commit -m "feat(webapp): W1 phone bottom sheet component"
```

---

### Task 11: Edit screen + app.js boot

**Files:**
- Create: `webapp/src/ui/screens/edit.js`
- Create: `webapp/app.js`

- [ ] **Step 1: Create edit.js — main form screen**

```javascript
// webapp/src/ui/screens/edit.js
// @ts-check
import { el } from "../../utils/dom.js";
import { createField } from "../components/field.js";
import { createSelectField } from "../components/select-field.js";
import { createPhoneList } from "../components/phone-list.js";
import { createPhoneSheet } from "../components/phone-sheet.js";
import {
  t, getLang, LABELS, CITIES_RU, CITIES_UZ,
  BLOOD_TYPES, BLOOD_TYPE_DISPLAY_UZ,
} from "../../i18n.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/**
 * Build city options for current language.
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function cityOptions() {
  const lang = getLang();
  const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
  return CITIES_RU.map((val, i) => ({ value: val, label: labels[i] }));
}

/**
 * Build blood type options for current language.
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function bloodTypeOptions() {
  const lang = getLang();
  return BLOOD_TYPES.map((val) => {
    const label = lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val;
    return { value: val, label };
  });
}

/**
 * Build children_count options (0–10).
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function childrenOptions() {
  return Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * Build cesarean_count options (0–5).
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function cesareanOptions() {
  return Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * Create the edit form screen.
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createEditScreen(data) {
  const components = [];
  const container = el("div");

  const formBody = el("div", "form-body");

  // --- Section 1: Contact fields ---
  formBody.appendChild(el("div", "section-label", t("Контактные данные", "Kontakt ma'lumotlari")));
  const fieldsGroup = el("div", "group");

  // Text fields
  const nameField = createField("name", data.name, { enterkeyhint: "next" });
  components.push(nameField);
  fieldsGroup.appendChild(nameField.el);

  // City select
  const cityField = createSelectField("city", data.city, cityOptions());
  components.push(cityField);
  fieldsGroup.appendChild(cityField.el);

  // Numeric fields
  const ageField = createField("age", data.age, { inputmode: "numeric", enterkeyhint: "next" });
  components.push(ageField);
  fieldsGroup.appendChild(ageField.el);

  const heightField = createField("height", data.height, { inputmode: "numeric", enterkeyhint: "next" });
  components.push(heightField);
  fieldsGroup.appendChild(heightField.el);

  const weightField = createField("weight", data.weight, { inputmode: "numeric", enterkeyhint: "next" });
  components.push(weightField);
  fieldsGroup.appendChild(weightField.el);

  // Dropdown fields
  const childrenField = createSelectField("children_count", data.children_count, childrenOptions());
  components.push(childrenField);
  fieldsGroup.appendChild(childrenField.el);

  const cesareanField = createSelectField("cesarean_count", data.cesarean_count, cesareanOptions());
  components.push(cesareanField);
  fieldsGroup.appendChild(cesareanField.el);

  const bloodField = createSelectField("blood_type", data.blood_type, bloodTypeOptions());
  components.push(bloodField);
  fieldsGroup.appendChild(bloodField.el);

  formBody.appendChild(fieldsGroup);

  // --- Section 2: Phones ---
  const phoneList = createPhoneList(data.phones, {
    onPhoneTap(phone) {
      openSheet(phone, "edit");
    },
    onAddTap() {
      openSheet(undefined, "add");
    },
  });
  components.push(phoneList);
  formBody.appendChild(phoneList.el);

  container.appendChild(formBody);

  // --- Bottom sheet (added to container, positioned fixed) ---
  /** @type {ReturnType<typeof createPhoneSheet> | null} */
  let currentSheet = null;

  /**
   * @param {PhoneData | undefined} phone
   * @param {"edit" | "add"} mode
   */
  function openSheet(phone, mode) {
    // Clean up previous sheet
    currentSheet?.destroy();
    currentSheet?.el.remove();
    currentSheet?.overlay.remove();

    const sheet = createPhoneSheet({ phone, mode }, {
      onClose() {
        currentSheet?.el.remove();
        currentSheet?.overlay.remove();
        currentSheet = null;
      },
    });
    currentSheet = sheet;
    document.body.appendChild(sheet.overlay);
    document.body.appendChild(sheet.el);

    // Trigger animation in next frame
    requestAnimationFrame(() => sheet.open());
  }

  return {
    el: container,
    destroy() {
      for (const c of components) c.destroy();
      currentSheet?.destroy();
      currentSheet?.el.remove();
      currentSheet?.overlay.remove();
    },
  };
}
```

- [ ] **Step 2: Create app.js — boot**

```javascript
// webapp/app.js
// @ts-check
import { initLang } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { createEditScreen } from "./src/ui/screens/edit.js";

const tg = window.Telegram?.WebApp;

// Telegram lifecycle — MUST be in this order
if (tg) {
  tg.ready();
  tg.expand();
  if (tg.isVersionAtLeast("7.7")) {
    tg.disableVerticalSwipes();
  }
}

// Init language from Telegram SDK
initLang();

// Mount edit screen with mock data (W1 — no API calls)
const app = /** @type {HTMLElement} */ (document.getElementById("app"));
const screen = createEditScreen(MOCK_CONTACT);
app.appendChild(screen.el);
```

- [ ] **Step 3: Test in browser**

Run: `cd webapp && python3 -m http.server 8080`
Open `http://localhost:8080` — should see:
- Grey background with 2 grouped sections
- 8 form fields with mock data (name "Мухаббатхон Абдурахманова", city "Ташкент", etc.)
- Phone list with 2 phones, ⭐ on primary, T/W badges
- "➕ Добавить номер" button
- Tap phone → bottom sheet slides up
- Tap "➕ Добавить номер" → empty bottom sheet

- [ ] **Step 4: Commit**

```bash
git add webapp/app.js webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): W1 edit screen + app boot with mock data"
```

---

### Task 12: Biome lint + final check

**Files:**
- Modify: any files flagged by Biome

- [ ] **Step 1: Run Biome lint**

Run: `cd webapp && ~/.local/bin/biome check --write .`
Fix any issues reported.

- [ ] **Step 2: Run Biome format**

Run: `cd webapp && ~/.local/bin/biome format --write .`

- [ ] **Step 3: Run all tests**

Run: `cd webapp && node --test tests/*.test.js`
Expected: all tests pass.

- [ ] **Step 4: Final browser check**

Open `http://localhost:8080` and verify:
- [ ] Form renders with all 8 fields + phones
- [ ] Section labels visible ("Контактные данные", "Телефоны")
- [ ] Text inputs show mock values
- [ ] Dropdowns show selected values with chevron
- [ ] Phone rows show flag, number, ⭐, badges
- [ ] Tap phone → bottom sheet with edit fields
- [ ] Tap "➕ Добавить номер" → empty bottom sheet
- [ ] Tap overlay → sheet closes
- [ ] Toggle switches animate

- [ ] **Step 5: Commit all lint fixes**

```bash
git add webapp/
git commit -m "style(webapp): W1 biome lint + format fixes"
```

---

### Task 13: Update docs/webapp/edit-form.md and webapp rules

**Files:**
- Verify: `docs/webapp/edit-form.md` matches implementation
- Verify: `.claude/rules/webapp.md` project structure is up to date

- [ ] **Step 1: Verify spec matches code**

Skim `docs/webapp/edit-form.md` — all fields, sections, phone sheet, skeleton described. No updates needed unless implementation diverged.

- [ ] **Step 2: Verify project structure in webapp.md**

Compare file tree in `.claude/rules/webapp.md` with actual files created. Update if new files were added that aren't listed.

- [ ] **Step 3: Commit any doc updates**

```bash
git add docs/ .claude/rules/
git commit -m "docs(webapp): W1 sync spec and project structure"
```
