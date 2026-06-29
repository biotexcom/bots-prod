# W4: Phone Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make phone list fully interactive — add, edit, delete, make primary — with validation, dirty tracking, and API integration.

**Architecture:** Phone state lives in a dedicated `phone-manager.js` (mutable array + business rules). UI components (`phone-list`, `phone-sheet`) are stateless — they render what the manager provides and call back on user actions. A new `edit-phones.js` orchestrator wires manager ↔ UI, dispatches `change` events for dirty tracking. This splits the oversized `edit.js` (301→~180 lines).

**Tech Stack:** Vanilla JS ESM, no frameworks, no build tools. Tests via `node:test`.

---

## File Structure

### New files
| File | Responsibility | ~Lines |
|------|---------------|--------|
| `src/utils/phone.js` | Shared phone helpers: findCountry, formatPhone, assemblePhone, stripDialCode | 45 |
| `src/phone-validation.js` | Pure validation: validatePhoneNumber, validateUsername, PHONE_LENGTHS | 45 |
| `src/phone-manager.js` | Phone list state: add/update/remove/makePrimary, isDirty, getPayload | 100 |
| `src/ui/components/toggle-row.js` | Extracted from phone-sheet: iOS toggle switch + isChecked() | 50 |
| `src/ui/screens/edit-phones.js` | Phone section orchestrator: manager + list + sheet wiring | 130 |
| `tests/phone-validation.test.js` | Validation rule tests | 80 |
| `tests/phone-manager.test.js` | Manager state + business rule tests | 120 |

### Modified files
| File | What changes |
|------|-------------|
| `src/i18n.js` | Add `PHONE_ERRORS` export (6 bilingual error messages) |
| `src/ui/components/phone-list.js` | Add `rerender(phones)`, use shared phone utils, full event delegation |
| `src/ui/components/phone-sheet.js` | Rewrite: callbacks (onSave/onStar/onDelete/onAdd/onClose), validation, getValue(), use toggle-row.js + phone utils |
| `src/ui/screens/edit.js` | Replace inline phone code with `createPhoneSection()`, isDirty/getFormData include phones |
| `app.js` | Remove `phonesPayload` passthrough — `getFormData()` now returns phones |
| `css/phone.css` | Add `.sheet-error` style |
| `.claude/rules/webapp.md` | Update project structure |

---

## Task 1: Phone utilities + i18n strings

**Files:**
- Create: `webapp/src/utils/phone.js`
- Modify: `webapp/src/i18n.js`
- Modify: `webapp/src/ui/components/phone-list.js` (import change only)

- [ ] **Step 1: Create `src/utils/phone.js`**

Extract `findCountry` and `formatPhone` (currently duplicated in phone-list.js and phone-sheet.js) into shared utils. Add `assemblePhone` and `stripDialCode` for sheet value handling.

```js
// @ts-check
import { COUNTRY_CODES } from "../i18n.js";

/**
 * Find country entry by ISO code.
 * @param {string} code
 */
export function findCountry(code) {
  return COUNTRY_CODES.find((c) => c.code === code) ?? COUNTRY_CODES[0];
}

/**
 * Format phone for display: +998901234567 → +998 90 123 45 67
 * @param {string} phone
 * @returns {string}
 */
export function formatPhone(phone) {
  const clean = phone.replace(/\D/g, "");
  if (clean.length <= 5) return phone;
  return phone.replace(/(\+\d{1,3})(\d{2})(\d{3})(\d{2})(\d{2})/, "$1 $2 $3 $4 $5");
}

/**
 * Build full international phone from country code + local digits.
 * @param {string} countryCode
 * @param {string} localDigits
 * @returns {string}
 */
export function assemblePhone(countryCode, localDigits) {
  return `${findCountry(countryCode).dial}${localDigits}`;
}

/**
 * Strip dial code prefix to get local digits.
 * @param {string} phone — full international (+998901234567)
 * @param {string} countryCode
 * @returns {string}
 */
export function stripDialCode(phone, countryCode) {
  const dial = findCountry(countryCode).dial.replace("+", "");
  return phone.replace(`+${dial}`, "").trim();
}
```

- [ ] **Step 2: Add PHONE_ERRORS to i18n.js**

Append after the `ERRORS` export in `src/i18n.js`:

```js
/** Phone validation error messages. */
export const PHONE_ERRORS = {
  phone_required: { ru: "Введите номер", uz: "Raqamni kiriting" },
  phone_digits_only: { ru: "Только цифры", uz: "Faqat raqamlar" },
  phone_wrong_length: { ru: "Неверная длина номера", uz: "Raqam uzunligi noto'g'ri" },
  username_invalid_chars: { ru: "Только буквы, цифры и _", uz: "Faqat harflar, raqamlar va _" },
  username_too_short: { ru: "Минимум 5 символов", uz: "Kamida 5 belgi" },
  username_too_long: { ru: "Максимум 32 символа", uz: "Ko'pi bilan 32 belgi" },
};
```

- [ ] **Step 3: Update phone-list.js imports**

Replace the local `findCountry` and `formatPhone` functions in `src/ui/components/phone-list.js` with imports from the shared utils:

```js
// Remove: import { COUNTRY_CODES, t } from "../../i18n.js";
// Replace with:
import { t } from "../../i18n.js";
import { findCountry, formatPhone } from "../../utils/phone.js";
```

Delete the local `formatPhone` function (lines 23-28) and `findCountry` function (lines 33-36) from phone-list.js.

- [ ] **Step 4: Verify existing tests still pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: All 73 existing tests pass (no regressions from import changes).

- [ ] **Step 5: Commit**

```
feat(webapp): extract shared phone utils + add phone error i18n
```

---

## Task 2: Phone validation + tests

**Files:**
- Create: `webapp/src/phone-validation.js`
- Create: `webapp/tests/phone-validation.test.js`

- [ ] **Step 1: Create `src/phone-validation.js`**

```js
// @ts-check

/** Expected local digit count per country code. */
export const PHONE_LENGTHS = /** @type {Record<string, number>} */ ({
  UZ: 9,
  KZ: 10,
  UA: 9,
  MD: 8,
  RU: 10,
  TR: 10,
  KG: 9,
});

/**
 * Validate local phone digits for a country.
 * @param {string} digits — local part only (no dial code)
 * @param {string} countryCode — ISO alpha-2
 * @returns {string | null} — error key or null
 */
export function validatePhoneNumber(digits, countryCode) {
  if (digits === "") return "phone_required";
  if (!/^\d+$/.test(digits)) return "phone_digits_only";
  const expected = PHONE_LENGTHS[countryCode];
  if (expected && digits.length !== expected) return "phone_wrong_length";
  return null;
}

/**
 * Validate Telegram username (without @ prefix).
 * @param {string} value
 * @returns {string | null} — error key or null
 */
export function validateUsername(value) {
  if (value === "") return null;
  if (!/^[a-zA-Z0-9_]+$/.test(value)) return "username_invalid_chars";
  if (value.length < 5) return "username_too_short";
  if (value.length > 32) return "username_too_long";
  return null;
}
```

- [ ] **Step 2: Create `tests/phone-validation.test.js`**

```js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  PHONE_LENGTHS,
  validatePhoneNumber,
  validateUsername,
} from "../src/phone-validation.js";

describe("validatePhoneNumber", () => {
  it("returns phone_required for empty string", () => {
    assert.equal(validatePhoneNumber("", "UZ"), "phone_required");
  });

  it("returns phone_digits_only for non-digit input", () => {
    assert.equal(validatePhoneNumber("90abc", "UZ"), "phone_digits_only");
  });

  it("returns null for valid UZ number (9 digits)", () => {
    assert.equal(validatePhoneNumber("901234567", "UZ"), null);
  });

  it("returns phone_wrong_length for short UZ number", () => {
    assert.equal(validatePhoneNumber("90123", "UZ"), "phone_wrong_length");
  });

  it("returns phone_wrong_length for long UZ number", () => {
    assert.equal(validatePhoneNumber("9012345678", "UZ"), "phone_wrong_length");
  });

  it("validates KZ 10 digits", () => {
    assert.equal(validatePhoneNumber("7011234567", "KZ"), null);
    assert.equal(validatePhoneNumber("701123456", "KZ"), "phone_wrong_length");
  });

  it("validates MD 8 digits", () => {
    assert.equal(validatePhoneNumber("69123456", "MD"), null);
    assert.equal(validatePhoneNumber("691234567", "MD"), "phone_wrong_length");
  });

  it("returns null for unknown country code (no length check)", () => {
    assert.equal(validatePhoneNumber("12345", "XX"), null);
  });

  it("PHONE_LENGTHS has all 7 countries", () => {
    const codes = ["UZ", "KZ", "UA", "MD", "RU", "TR", "KG"];
    for (const code of codes) {
      assert.ok(PHONE_LENGTHS[code], `Missing PHONE_LENGTHS for ${code}`);
    }
  });
});

describe("validateUsername", () => {
  it("returns null for empty string (optional)", () => {
    assert.equal(validateUsername(""), null);
  });

  it("returns null for valid username", () => {
    assert.equal(validateUsername("user_name123"), null);
  });

  it("returns username_too_short for < 5 chars", () => {
    assert.equal(validateUsername("abcd"), "username_too_short");
  });

  it("returns null for exactly 5 chars", () => {
    assert.equal(validateUsername("abcde"), null);
  });

  it("returns username_too_long for > 32 chars", () => {
    assert.equal(validateUsername("a".repeat(33)), "username_too_long");
  });

  it("returns null for exactly 32 chars", () => {
    assert.equal(validateUsername("a".repeat(32)), null);
  });

  it("returns username_invalid_chars for special chars", () => {
    assert.equal(validateUsername("user@name"), "username_invalid_chars");
    assert.equal(validateUsername("user.name"), "username_invalid_chars");
    assert.equal(validateUsername("user name"), "username_invalid_chars");
  });

  it("allows underscores and digits", () => {
    assert.equal(validateUsername("_test_123_"), null);
  });
});
```

- [ ] **Step 3: Run tests**

Run: `cd webapp && node --test tests/phone-validation.test.js`
Expected: All tests pass.

- [ ] **Step 4: Commit**

```
feat(webapp): add phone number + username validation
```

---

## Task 3: Phone manager + tests

**Files:**
- Create: `webapp/src/phone-manager.js`
- Create: `webapp/tests/phone-manager.test.js`

- [ ] **Step 1: Create `src/phone-manager.js`**

```js
// @ts-check

/**
 * @typedef {import("./ui/components/phone-list.js").PhoneData} PhoneData
 */

/**
 * @typedef {{
 *   phone: string,
 *   country_code: string,
 *   is_primary: boolean,
 *   has_telegram: boolean,
 *   telegram_username: string | null,
 *   has_whatsapp: boolean,
 * }} PhonePayload
 */

let nextTempId = -1;

/**
 * Serialize phones for dirty comparison (sorted, no id).
 * @param {PhoneData[]} list
 * @returns {string}
 */
function serialize(list) {
  const cleaned = list.map((p) => ({
    phone: p.phone,
    country_code: p.country_code,
    is_primary: p.is_primary,
    has_telegram: p.has_telegram,
    telegram_username: p.telegram_username,
    has_whatsapp: p.has_whatsapp,
  }));
  cleaned.sort((a, b) => a.phone.localeCompare(b.phone));
  return JSON.stringify(cleaned);
}

/**
 * Create phone list state manager.
 * @param {PhoneData[]} initialPhones
 */
export function createPhoneManager(initialPhones) {
  /** @type {PhoneData[]} */
  let phones = initialPhones.map((p) => ({ ...p }));
  const snapshot = serialize(initialPhones);

  return {
    /** @returns {PhoneData[]} */
    getPhones() {
      return phones;
    },

    /** @returns {boolean} */
    canAdd() {
      return phones.length < 5;
    },

    /**
     * @param {number} id
     * @returns {boolean}
     */
    canDelete(id) {
      const phone = phones.find((p) => p.id === id);
      if (!phone || phone.is_primary) return false;
      return phones.length > 1;
    },

    /**
     * Add a new phone. Auto-primary if first.
     * @param {PhonePayload} data
     */
    add(data) {
      if (phones.length >= 5) return;
      const isPrimary = phones.length === 0 || data.is_primary;
      phones.push({ ...data, id: nextTempId--, is_primary: isPrimary });
    },

    /**
     * Update an existing phone by ID.
     * @param {number} id
     * @param {PhonePayload} data
     */
    update(id, data) {
      const idx = phones.findIndex((p) => p.id === id);
      if (idx === -1) return;
      phones[idx] = { ...phones[idx], ...data, id };
    },

    /**
     * Remove a phone by ID. No-op if can't delete.
     * @param {number} id
     */
    remove(id) {
      if (!this.canDelete(id)) return;
      phones = phones.filter((p) => p.id !== id);
    },

    /**
     * Set a phone as primary. Un-primaries all others.
     * @param {number} id
     */
    makePrimary(id) {
      for (const p of phones) {
        p.is_primary = p.id === id;
      }
    },

    /** @returns {boolean} */
    isDirty() {
      return serialize(phones) !== snapshot;
    },

    /**
     * Phones for API payload (strips id).
     * @returns {PhonePayload[]}
     */
    getPayload() {
      return phones.map((p) => ({
        phone: p.phone,
        country_code: p.country_code,
        is_primary: p.is_primary,
        has_telegram: p.has_telegram,
        telegram_username: p.telegram_username,
        has_whatsapp: p.has_whatsapp,
      }));
    },
  };
}
```

- [ ] **Step 2: Create `tests/phone-manager.test.js`**

```js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { createPhoneManager } from "../src/phone-manager.js";

/** @returns {import("../src/ui/components/phone-list.js").PhoneData} */
function makePhone(overrides = {}) {
  return {
    id: 1,
    phone: "+998901234567",
    country_code: "UZ",
    is_primary: true,
    has_telegram: false,
    telegram_username: null,
    has_whatsapp: false,
    ...overrides,
  };
}

describe("createPhoneManager", () => {
  describe("getPhones", () => {
    it("returns copy of initial phones", () => {
      const initial = [makePhone()];
      const mgr = createPhoneManager(initial);
      assert.equal(mgr.getPhones().length, 1);
      assert.equal(mgr.getPhones()[0].phone, "+998901234567");
    });
  });

  describe("add", () => {
    it("adds a new phone with temp negative id", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.add({
        phone: "+998917654321",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones().length, 2);
      assert.ok(mgr.getPhones()[1].id < 0);
    });

    it("auto-primary when adding to empty list", () => {
      const mgr = createPhoneManager([]);
      mgr.add({
        phone: "+998901234567",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones()[0].is_primary, true);
    });

    it("rejects when 5 phones exist", () => {
      const phones = Array.from({ length: 5 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+99890000000${i}`, is_primary: i === 0 }),
      );
      const mgr = createPhoneManager(phones);
      mgr.add({
        phone: "+998909999999",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones().length, 5);
    });
  });

  describe("canAdd", () => {
    it("true when < 5 phones", () => {
      const mgr = createPhoneManager([makePhone()]);
      assert.equal(mgr.canAdd(), true);
    });

    it("false when 5 phones", () => {
      const phones = Array.from({ length: 5 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+99890000000${i}`, is_primary: i === 0 }),
      );
      assert.equal(createPhoneManager(phones).canAdd(), false);
    });
  });

  describe("remove", () => {
    it("removes non-primary phone", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(2);
      assert.equal(mgr.getPhones().length, 1);
    });

    it("refuses to remove primary phone", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(1);
      assert.equal(mgr.getPhones().length, 2);
    });

    it("refuses to remove the only phone", () => {
      const mgr = createPhoneManager([makePhone({ id: 1, is_primary: false })]);
      mgr.remove(1);
      assert.equal(mgr.getPhones().length, 1);
    });
  });

  describe("canDelete", () => {
    it("false for primary", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, is_primary: false }),
      ]);
      assert.equal(mgr.canDelete(1), false);
    });

    it("false for only phone", () => {
      const mgr = createPhoneManager([makePhone({ id: 1, is_primary: false })]);
      assert.equal(mgr.canDelete(1), false);
    });

    it("true for non-primary with siblings", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, is_primary: false }),
      ]);
      assert.equal(mgr.canDelete(2), true);
    });

    it("false for unknown id", () => {
      const mgr = createPhoneManager([makePhone()]);
      assert.equal(mgr.canDelete(999), false);
    });
  });

  describe("makePrimary", () => {
    it("sets target as primary, clears others", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.makePrimary(2);
      assert.equal(mgr.getPhones()[0].is_primary, false);
      assert.equal(mgr.getPhones()[1].is_primary, true);
    });
  });

  describe("update", () => {
    it("updates phone fields by id", () => {
      const mgr = createPhoneManager([makePhone({ id: 1 })]);
      mgr.update(1, {
        phone: "+998999999999",
        country_code: "UZ",
        is_primary: true,
        has_telegram: true,
        telegram_username: "newuser",
        has_whatsapp: true,
      });
      const p = mgr.getPhones()[0];
      assert.equal(p.phone, "+998999999999");
      assert.equal(p.has_telegram, true);
      assert.equal(p.telegram_username, "newuser");
    });

    it("no-op for unknown id", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.update(999, {
        phone: "+000",
        country_code: "XX",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones()[0].phone, "+998901234567");
    });
  });

  describe("isDirty", () => {
    it("false initially", () => {
      const mgr = createPhoneManager([makePhone()]);
      assert.equal(mgr.isDirty(), false);
    });

    it("true after add", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.add({
        phone: "+998917654321",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.isDirty(), true);
    });

    it("true after remove", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(2);
      assert.equal(mgr.isDirty(), true);
    });

    it("true after makePrimary", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.makePrimary(2);
      assert.equal(mgr.isDirty(), true);
    });

    it("true after field update", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.update(1, {
        phone: "+998901234567",
        country_code: "UZ",
        is_primary: true,
        has_telegram: true,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.isDirty(), true);
    });
  });

  describe("getPayload", () => {
    it("returns phones without id field", () => {
      const mgr = createPhoneManager([makePhone()]);
      const payload = mgr.getPayload();
      assert.equal(payload.length, 1);
      assert.equal("id" in payload[0], false);
      assert.equal(payload[0].phone, "+998901234567");
      assert.equal(payload[0].country_code, "UZ");
    });
  });
});
```

- [ ] **Step 3: Run tests**

Run: `cd webapp && node --test tests/phone-manager.test.js`
Expected: All tests pass.

- [ ] **Step 4: Commit**

```
feat(webapp): add phone manager with business rules
```

---

## Task 4: Extract toggle-row + rewrite phone-sheet

**Files:**
- Create: `webapp/src/ui/components/toggle-row.js`
- Rewrite: `webapp/src/ui/components/phone-sheet.js`
- Modify: `webapp/css/phone.css`

- [ ] **Step 1: Create `src/ui/components/toggle-row.js`**

Extract the `createToggleRow` function from phone-sheet.js into its own file. Add `isChecked()` getter needed by the sheet's `getValue()`.

```js
// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create an iOS-style toggle row with badge icon.
 * @param {string} badgeClass
 * @param {string} badgeText
 * @param {string} label
 * @param {boolean} initial
 * @param {AbortController} controller
 * @returns {{ el: HTMLElement, isChecked: () => boolean, onChange: ((on: boolean) => void) | null }}
 */
export function createToggleRow(badgeClass, badgeText, label, initial, controller) {
  const row = el("div", "toggle-row");

  const icon = el("span", "toggle-icon");
  icon.appendChild(el("span", `${badgeClass} toggle-badge-icon`, badgeText));
  row.appendChild(icon);

  row.appendChild(el("span", "toggle-label", label));

  const toggle = el("button", "toggle-switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(initial));
  toggle.appendChild(el("span", "toggle-knob"));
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

  return {
    el: row,
    isChecked() {
      return toggle.getAttribute("aria-checked") === "true";
    },
    set onChange(fn) {
      onChange = fn;
    },
    get onChange() {
      return onChange;
    },
  };
}
```

- [ ] **Step 2: Add `.sheet-error` style to `css/phone.css`**

Append to phone.css:

```css
.sheet-error {
  color: var(--destructive);
  font-size: 13px;
  padding: 2px 0 4px;
}
```

- [ ] **Step 3: Rewrite `src/ui/components/phone-sheet.js`**

Full rewrite with callbacks, validation, getValue(). Key changes from W1 version:
- Import toggle-row.js (extracted), phone utils (shared), phone-validation
- Accept `SheetCallbacks`: `onSave`, `onStar`, `onDelete`, `onAdd`, `onClose`
- Accept `canDelete`/`canMakePrimary` booleans to control button visibility
- `getValue()` reads current inputs, assembles full phone
- `validateCurrent()` validates number + username, shows errors
- Edit mode: overlay click validates → onSave → close. Star button validates → onStar → close. Delete → onDelete → close.
- Add mode: Add button validates → onAdd → close. Cancel → close.
- Input filters: strip non-digits from phone, strip invalid chars from username

```js
// @ts-check
import { COUNTRY_CODES, getLang, PHONE_ERRORS, t } from "../../i18n.js";
import { validatePhoneNumber, validateUsername } from "../../phone-validation.js";
import { assemblePhone, findCountry, formatPhone, stripDialCode } from "../../utils/phone.js";
import { el } from "../../utils/dom.js";
import { createToggleRow } from "./toggle-row.js";

/** @typedef {import("./phone-list.js").PhoneData} PhoneData */
/** @typedef {import("../../phone-manager.js").PhonePayload} PhonePayload */

/**
 * @typedef {{
 *   onSave?: (data: PhoneData) => void,
 *   onStar?: (data: PhoneData) => void,
 *   onDelete?: (id: number) => void,
 *   onAdd?: (data: PhonePayload) => void,
 *   onClose?: () => void,
 * }} SheetCallbacks
 */

/**
 * @param {{ phone?: PhoneData, mode: "edit" | "add", canDelete?: boolean, canMakePrimary?: boolean }} opts
 * @param {SheetCallbacks} [callbacks]
 * @returns {{ el: HTMLElement, overlay: HTMLElement, open: () => void, destroy: () => void }}
 */
export function createPhoneSheet(opts, callbacks = {}) {
  const controller = new AbortController();
  const { phone, mode } = opts;
  const isEdit = mode === "edit";

  const overlay = el("div", "sheet-overlay");
  const sheet = el("div", "sheet");
  sheet.appendChild(el("div", "sheet-handle"));

  // Title: flag + formatted number (edit) or "New number" (add)
  const title = el("div", "sheet-title");
  if (isEdit && phone) {
    const c = findCountry(phone.country_code);
    title.textContent = `${c.flag} ${formatPhone(phone.phone)}`;
  } else {
    title.textContent = t("Новый номер", "Yangi raqam");
  }
  sheet.appendChild(title);

  // Country code select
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

  // Phone number input
  const numberField = el("div", "sheet-field");
  numberField.appendChild(el("span", "sheet-field-label", t("Номер", "Raqam")));
  const numberInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  numberInput.className = "sheet-input";
  numberInput.inputMode = "tel";
  numberInput.placeholder = t("Введите номер", "Raqamni kiriting");
  if (isEdit && phone) {
    numberInput.value = stripDialCode(phone.phone, phone.country_code);
  }
  numberField.appendChild(numberInput);
  sheet.appendChild(numberField);

  const numberError = el("div", "sheet-error");
  numberError.hidden = true;
  numberError.setAttribute("role", "alert");
  sheet.appendChild(numberError);

  // Strip non-digits as user types
  numberInput.addEventListener(
    "input",
    () => {
      const clean = numberInput.value.replace(/\D/g, "");
      if (clean !== numberInput.value) numberInput.value = clean;
      if (!numberError.hidden) clearErrors();
    },
    { signal: controller.signal },
  );

  // Telegram toggle
  const tgRow = createToggleRow(
    "phone-badge phone-badge-tg", "T", "Telegram",
    phone?.has_telegram ?? false, controller,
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

  const usernameError = el("div", "sheet-error");
  usernameError.hidden = true;
  usernameError.setAttribute("role", "alert");
  sheet.appendChild(usernameError);

  // Strip invalid chars from username
  usernameInput.addEventListener(
    "input",
    () => {
      const clean = usernameInput.value.replace(/[^a-zA-Z0-9_]/g, "");
      if (clean !== usernameInput.value) usernameInput.value = clean;
      if (!usernameError.hidden) clearErrors();
    },
    { signal: controller.signal },
  );

  tgRow.onChange = (on) => {
    usernameRow.hidden = !on;
  };

  // WhatsApp toggle
  const waRow = createToggleRow(
    "phone-badge phone-badge-wa", "W", "WhatsApp",
    phone?.has_whatsapp ?? false, controller,
  );
  sheet.appendChild(waRow.el);

  // --- Value reading + validation ---

  function clearErrors() {
    numberError.hidden = true;
    numberError.textContent = "";
    usernameError.hidden = true;
    usernameError.textContent = "";
  }

  /** @returns {PhonePayload} */
  function getValue() {
    const code = countrySelect.value;
    const digits = numberInput.value.replace(/\D/g, "");
    return {
      phone: assemblePhone(code, digits),
      country_code: code,
      is_primary: phone?.is_primary ?? false,
      has_telegram: tgRow.isChecked(),
      telegram_username: tgRow.isChecked() ? (usernameInput.value.trim() || null) : null,
      has_whatsapp: waRow.isChecked(),
    };
  }

  /** @returns {boolean} */
  function validateCurrent() {
    clearErrors();
    const lang = getLang();
    const digits = numberInput.value.replace(/\D/g, "");

    const phoneErr = validatePhoneNumber(digits, countrySelect.value);
    if (phoneErr) {
      numberError.textContent = PHONE_ERRORS[phoneErr]?.[lang] ?? phoneErr;
      numberError.hidden = false;
      numberInput.focus();
      return false;
    }

    if (tgRow.isChecked() && usernameInput.value.trim()) {
      const userErr = validateUsername(usernameInput.value.trim());
      if (userErr) {
        usernameError.textContent = PHONE_ERRORS[userErr]?.[lang] ?? userErr;
        usernameError.hidden = false;
        usernameInput.focus();
        return false;
      }
    }
    return true;
  }

  // --- Action buttons ---
  const actions = el("div", "sheet-actions");
  if (isEdit && phone) {
    if (opts.canMakePrimary !== false) {
      const starBtn = el("button", "sheet-btn sheet-btn-primary",
        t("⭐ Сделать основным", "⭐ Asosiy qilish"));
      starBtn.addEventListener("click", () => {
        if (!validateCurrent()) return;
        callbacks.onStar?.({ ...getValue(), id: phone.id, is_primary: true });
        doClose();
      }, { signal: controller.signal });
      actions.appendChild(starBtn);
    }
    if (opts.canDelete !== false) {
      const deleteBtn = el("button", "sheet-btn sheet-btn-danger", t("Удалить", "O'chirish"));
      deleteBtn.addEventListener("click", () => {
        callbacks.onDelete?.(phone.id);
        doClose();
      }, { signal: controller.signal });
      actions.appendChild(deleteBtn);
    }
  } else {
    const cancelBtn = el("button", "sheet-btn sheet-btn-cancel", t("Отмена", "Bekor qilish"));
    const addBtn = el("button", "sheet-btn sheet-btn-primary", t("Добавить", "Qo'shish"));
    cancelBtn.addEventListener("click", () => doClose(), { signal: controller.signal });
    addBtn.addEventListener("click", () => {
      if (!validateCurrent()) return;
      callbacks.onAdd?.(getValue());
      doClose();
    }, { signal: controller.signal });
    actions.append(cancelBtn, addBtn);
  }
  sheet.appendChild(actions);

  // --- Close handling ---
  overlay.addEventListener("click", () => {
    if (isEdit && phone) {
      if (!validateCurrent()) return;
      callbacks.onSave?.({ ...getValue(), id: phone.id });
    }
    doClose();
  }, { signal: controller.signal });

  function doClose() {
    overlay.classList.remove("active");
    sheet.classList.remove("active");
    callbacks.onClose?.();
  }

  function open() {
    overlay.classList.add("active");
    sheet.classList.add("active");
    if (!isEdit) requestAnimationFrame(() => numberInput.focus());
  }

  return { el: sheet, overlay, open, destroy: () => controller.abort() };
}
```

- [ ] **Step 4: Verify all existing tests still pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: All tests pass (phone-sheet has no unit tests — tested via manual + integration).

- [ ] **Step 5: Commit**

```
feat(webapp): extract toggle-row, rewrite phone-sheet with callbacks + validation
```

---

## Task 5: Phone-list rerender + edit-phones section

**Files:**
- Modify: `webapp/src/ui/components/phone-list.js`
- Create: `webapp/src/ui/screens/edit-phones.js`

- [ ] **Step 1: Update `phone-list.js` — add rerender + full event delegation**

Rewrite phone-list.js to use shared phone utils, full event delegation (one listener for rows + add button), and a `rerender(phones)` method.

```js
// @ts-check
import { t } from "../../i18n.js";
import { findCountry, formatPhone } from "../../utils/phone.js";
import { el } from "../../utils/dom.js";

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
 * Create a single phone row element.
 * @param {PhoneData} phone
 * @returns {HTMLElement}
 */
function createPhoneRow(phone) {
  const row = el("div", "phone-row");
  row.dataset.phoneId = String(phone.id);

  if (phone.is_primary) {
    row.appendChild(el("span", "phone-primary", "⭐"));
  } else {
    row.appendChild(el("span", "phone-primary-spacer"));
  }

  row.appendChild(el("span", "phone-flag", findCountry(phone.country_code).flag));
  row.appendChild(el("span", "phone-number", formatPhone(phone.phone)));

  const badges = el("span", "phone-badges");
  if (phone.has_telegram) badges.appendChild(el("span", "phone-badge phone-badge-tg", "T"));
  if (phone.has_whatsapp) badges.appendChild(el("span", "phone-badge phone-badge-wa", "W"));
  row.appendChild(badges);

  return row;
}

/**
 * Create phone list section.
 * @param {PhoneData[]} initialPhones
 * @param {{ onPhoneTap?: (phone: PhoneData) => void, onAddTap?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, rerender: (phones: PhoneData[]) => void, destroy: () => void }}
 */
export function createPhoneList(initialPhones, callbacks = {}) {
  const controller = new AbortController();
  /** @type {PhoneData[]} */
  let phones = initialPhones;

  const container = el("div");
  container.appendChild(el("div", "section-label", t("Телефоны", "Telefonlar")));

  const group = el("div", "group");
  container.appendChild(group);

  /** Rebuild group contents from current phones. */
  function renderRows() {
    group.textContent = "";
    for (const phone of phones) {
      group.appendChild(createPhoneRow(phone));
    }
    if (phones.length < 5) {
      group.appendChild(el("div", "phone-add", t("➕ Добавить номер", "➕ Raqam qo'shish")));
    }
  }

  renderRows();

  // Single event delegation listener for rows + add button
  group.addEventListener(
    "click",
    (e) => {
      const target = /** @type {HTMLElement} */ (e.target);
      const row = target.closest(".phone-row");
      if (row) {
        const id = Number(/** @type {HTMLElement} */ (row).dataset.phoneId);
        const phone = phones.find((p) => p.id === id);
        if (phone) callbacks.onPhoneTap?.(phone);
        return;
      }
      if (target.closest(".phone-add")) {
        callbacks.onAddTap?.();
      }
    },
    { signal: controller.signal },
  );

  return {
    el: container,
    /** @param {PhoneData[]} newPhones */
    rerender(newPhones) {
      phones = newPhones;
      renderRows();
    },
    destroy() {
      controller.abort();
    },
  };
}
```

- [ ] **Step 2: Create `src/ui/screens/edit-phones.js`**

Orchestrator that wires phone-manager + phone-list + phone-sheet. Returns `{ el, isDirty, getPayload, destroy }` for integration with edit.js.

```js
// @ts-check
import { createPhoneManager } from "../../phone-manager.js";
import { createPhoneList } from "../components/phone-list.js";
import { createPhoneSheet } from "../components/phone-sheet.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/**
 * Create the phone section: list + manager + sheet orchestration.
 * Dispatches "change" event (bubbles) on any phone mutation for dirty tracking.
 *
 * @param {PhoneData[]} initialPhones
 * @returns {{ el: HTMLElement, isDirty: () => boolean, getPayload: () => import("../../phone-manager.js").PhonePayload[], destroy: () => void }}
 */
export function createPhoneSection(initialPhones) {
  const manager = createPhoneManager(initialPhones);
  /** @type {Array<{ destroy: () => void }>} */
  const cleanups = [];

  const phoneList = createPhoneList(manager.getPhones(), {
    onPhoneTap(phone) {
      openSheet(phone, "edit");
    },
    onAddTap() {
      openSheet(undefined, "add");
    },
  });
  cleanups.push(phoneList);

  const container = phoneList.el;

  /** @type {ReturnType<typeof createPhoneSheet> | null} */
  let currentSheet = null;

  function sync() {
    phoneList.rerender(manager.getPhones());
    container.dispatchEvent(new Event("change", { bubbles: true }));
  }

  /**
   * @param {PhoneData | undefined} phone
   * @param {"edit" | "add"} mode
   */
  function openSheet(phone, mode) {
    closeSheet();

    const isEdit = mode === "edit";
    const sheet = createPhoneSheet(
      {
        phone,
        mode,
        canDelete: isEdit && phone ? manager.canDelete(phone.id) : undefined,
        canMakePrimary: isEdit && phone ? !phone.is_primary : undefined,
      },
      {
        onSave(data) {
          manager.update(data.id, data);
          sync();
        },
        onStar(data) {
          manager.update(data.id, data);
          manager.makePrimary(data.id);
          sync();
        },
        onDelete(id) {
          manager.remove(id);
          sync();
        },
        onAdd(data) {
          manager.add(data);
          sync();
        },
        onClose() {
          closeSheet();
        },
      },
    );

    currentSheet = sheet;
    document.body.appendChild(sheet.overlay);
    document.body.appendChild(sheet.el);
    requestAnimationFrame(() => sheet.open());
  }

  function closeSheet() {
    if (!currentSheet) return;
    currentSheet.destroy();
    currentSheet.el.remove();
    currentSheet.overlay.remove();
    currentSheet = null;
  }

  return {
    el: container,
    isDirty() {
      return manager.isDirty();
    },
    getPayload() {
      return manager.getPayload();
    },
    destroy() {
      closeSheet();
      for (const c of cleanups) c.destroy();
    },
  };
}
```

- [ ] **Step 3: Verify all tests pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: All tests pass.

- [ ] **Step 4: Commit**

```
feat(webapp): add phone-list rerender + edit-phones orchestrator
```

---

## Task 6: Integrate into edit.js + app.js

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`
- Modify: `webapp/app.js`

- [ ] **Step 1: Rewrite `edit.js` — use createPhoneSection, remove inline phone code**

Replace the phone-list + phone-sheet imports and inline orchestration with `createPhoneSection`. Update `isDirty()` and `getFormData()` to include phones.

Key changes:
- Remove imports: `createPhoneList`, `createPhoneSheet`
- Add import: `createPhoneSection` from `./edit-phones.js`
- Replace phone list + sheet creation (lines 131-143) with `createPhoneSection(data.phones)`
- Remove `openSheet` function (lines 258-286)
- Update `isDirty()` to: `dirtyTracker.isDirty(getCurrentValues()) || phoneSection.isDirty()`
- Update `getFormData()` to include: `phones: phoneSection.getPayload()`
- Remove `currentSheet` variable and sheet cleanup from `destroy()`

The resulting file should be ~180 lines (down from 301).

Here is the full rewritten `edit.js`:

```js
// @ts-check

import { createDirtyTracker } from "../../form-tracker.js";
import {
  BLOOD_TYPE_DISPLAY_UZ,
  BLOOD_TYPES,
  CITIES_RU,
  CITIES_UZ,
  ERRORS,
  getLang,
  t,
} from "../../i18n.js";
import { el } from "../../utils/dom.js";
import { toTitleCase, validateAll, validateField } from "../../validation.js";
import { createField } from "../components/field.js";
import { createSelectField } from "../components/select-field.js";
import { createPhoneSection } from "./edit-phones.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/** @returns {import("../components/select-field.js").SelectOption[]} */
function cityOptions() {
  const lang = getLang();
  const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
  return CITIES_RU.map((val, i) => ({ value: val, label: labels[i] }));
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function bloodTypeOptions() {
  const lang = getLang();
  return BLOOD_TYPES.map((val) => {
    const label = lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val;
    return { value: val, label };
  });
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function childrenOptions() {
  return Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function cesareanOptions() {
  return Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * Create the edit form screen.
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @returns {{ el: HTMLElement, validate: () => boolean, isDirty: () => boolean, getFormData: () => Record<string, unknown>, setDisabled: (disabled: boolean) => void, destroy: () => void }}
 */
export function createEditScreen(data) {
  /** @type {Array<{ destroy: () => void }>} */
  const components = [];
  const controller = new AbortController();
  const container = el("div");
  const formBody = el("div", "form-body");

  // --- Section 1: Contact fields ---
  formBody.appendChild(el("div", "section-label", t("Контактные данные", "Kontakt ma'lumotlari")));
  const fieldsGroup = el("div", "group");

  const nameField = createField("name", data.name, { enterkeyhint: "next" });
  components.push(nameField);
  fieldsGroup.appendChild(nameField.el);

  const cityField = createSelectField("city", data.city, cityOptions());
  components.push(cityField);
  fieldsGroup.appendChild(cityField.el);

  const ageField = createField("age", data.age, { inputmode: "numeric", enterkeyhint: "next" });
  components.push(ageField);
  fieldsGroup.appendChild(ageField.el);

  const heightField = createField("height", data.height, {
    inputmode: "numeric",
    enterkeyhint: "next",
  });
  components.push(heightField);
  fieldsGroup.appendChild(heightField.el);

  const weightField = createField("weight", data.weight, {
    inputmode: "numeric",
    enterkeyhint: "done",
  });
  components.push(weightField);
  fieldsGroup.appendChild(weightField.el);

  const childrenField = createSelectField("children_count", data.children_count, childrenOptions());
  components.push(childrenField);
  fieldsGroup.appendChild(childrenField.el);

  const cesareanField = createSelectField(
    "cesarean_count",
    data.cesarean_count,
    cesareanOptions(),
  );
  components.push(cesareanField);
  fieldsGroup.appendChild(cesareanField.el);

  const bloodField = createSelectField("blood_type", data.blood_type, bloodTypeOptions());
  components.push(bloodField);
  fieldsGroup.appendChild(bloodField.el);

  formBody.appendChild(fieldsGroup);

  /** @type {Record<string, ReturnType<typeof createField>>} */
  const textFields = { name: nameField, age: ageField, height: heightField, weight: weightField };

  /** @type {Record<string, string>} */
  const initialValues = {
    name: data.name ?? "",
    city: data.city ?? "",
    age: data.age != null ? String(data.age) : "",
    height: data.height != null ? String(data.height) : "",
    weight: data.weight != null ? String(data.weight) : "",
    children_count: data.children_count != null ? String(data.children_count) : "",
    cesarean_count: data.cesarean_count != null ? String(data.cesarean_count) : "",
    blood_type: data.blood_type ?? "",
  };
  const dirtyTracker = createDirtyTracker(initialValues);

  // --- Section 2: Phones ---
  const phoneSection = createPhoneSection(data.phones);
  components.push(phoneSection);
  formBody.appendChild(phoneSection.el);

  container.appendChild(formBody);

  // --- Validation on blur ---
  formBody.addEventListener(
    "focusout",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field) return;
      const errorKey = validateField(input.name, input.value);
      if (errorKey) {
        field.showError(ERRORS[errorKey]?.[getLang()] ?? errorKey);
      } else {
        field.clearError();
      }
    },
    { signal: controller.signal },
  );

  // Clear error on input
  formBody.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field || !input.classList.contains("invalid")) return;
      if (!validateField(input.name, input.value)) field.clearError();
    },
    { signal: controller.signal },
  );

  /** @returns {Record<string, string>} */
  function getCurrentValues() {
    return {
      name: nameField.input.value,
      city: cityField.select.value,
      age: ageField.input.value,
      height: heightField.input.value,
      weight: weightField.input.value,
      children_count: childrenField.select.value,
      cesarean_count: cesareanField.select.value,
      blood_type: bloodField.select.value,
    };
  }

  /** @returns {boolean} */
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    for (const field of Object.values(textFields)) field.clearError();

    const lang = getLang();
    for (const { name, errorKey } of errors) {
      textFields[name].showError(ERRORS[errorKey]?.[lang] ?? errorKey);
    }

    if (errors.length > 0) {
      const first = textFields[errors[0].name];
      first.input.focus();
      requestAnimationFrame(() => {
        first.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
    }
    return errors.length === 0;
  }

  function isDirty() {
    return dirtyTracker.isDirty(getCurrentValues()) || phoneSection.isDirty();
  }

  /** @returns {Record<string, unknown>} */
  function getFormData() {
    const v = getCurrentValues();
    return {
      name: v.name.trim() ? toTitleCase(v.name) : null,
      city: v.city || null,
      age: v.age !== "" ? Number(v.age) : null,
      height: v.height !== "" ? Number(v.height) : null,
      weight: v.weight !== "" ? Number(v.weight) : null,
      children_count: v.children_count !== "" ? Number(v.children_count) : null,
      cesarean_count: v.cesarean_count !== "" ? Number(v.cesarean_count) : null,
      blood_type: v.blood_type || null,
      phones: phoneSection.getPayload(),
    };
  }

  /** @param {boolean} disabled */
  function setDisabled(disabled) {
    formBody.classList.toggle("form-disabled", disabled);
  }

  return {
    el: container,
    validate,
    isDirty,
    getFormData,
    setDisabled,
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
    },
  };
}
```

- [ ] **Step 2: Update `app.js` — remove phonesPayload**

In `app.js` `mountForm()` function:

1. Remove the `phonesPayload` variable (lines 114-123)
2. Change the save payload from `{ ...screen.getFormData(), phones: phonesPayload }` to just `screen.getFormData()` (which now includes phones)

Replace:
```js
const phonesPayload = data.phones.map((p) => ({
  phone: p.phone,
  country_code: p.country_code,
  is_primary: p.is_primary,
  has_telegram: p.has_telegram,
  telegram_username: p.telegram_username,
  has_whatsapp: p.has_whatsapp,
}));
```
with nothing (delete entirely).

Replace:
```js
const payload = { ...screen.getFormData(), phones: phonesPayload };
```
with:
```js
const payload = screen.getFormData();
```

- [ ] **Step 3: Verify all tests pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: All tests pass.

- [ ] **Step 4: Commit**

```
feat(webapp): integrate phone management into edit screen + app
```

---

## Task 7: Tests + docs + lint

**Files:**
- Create: `webapp/tests/phone-utils.test.js`
- Modify: `webapp/.claude/rules/webapp.md` → actually `.claude/rules/webapp.md`
- Run: Biome lint + format

- [ ] **Step 1: Create `tests/phone-utils.test.js`**

Test the shared phone utility functions:

```js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  assemblePhone,
  findCountry,
  formatPhone,
  stripDialCode,
} from "../src/utils/phone.js";

describe("findCountry", () => {
  it("finds UZ by code", () => {
    const c = findCountry("UZ");
    assert.equal(c.dial, "+998");
    assert.equal(c.flag, "🇺🇿");
  });

  it("returns first (UZ) for unknown code", () => {
    const c = findCountry("XX");
    assert.equal(c.code, "UZ");
  });
});

describe("formatPhone", () => {
  it("formats UZ number", () => {
    assert.equal(formatPhone("+998901234567"), "+998 90 123 45 67");
  });

  it("returns short numbers unchanged", () => {
    assert.equal(formatPhone("+998"), "+998");
  });
});

describe("assemblePhone", () => {
  it("combines dial code + digits", () => {
    assert.equal(assemblePhone("UZ", "901234567"), "+998901234567");
  });

  it("works for KZ", () => {
    assert.equal(assemblePhone("KZ", "7011234567"), "+77011234567");
  });
});

describe("stripDialCode", () => {
  it("strips UZ dial code", () => {
    assert.equal(stripDialCode("+998901234567", "UZ"), "901234567");
  });

  it("strips KZ dial code", () => {
    assert.equal(stripDialCode("+77011234567", "KZ"), "7011234567");
  });
});
```

- [ ] **Step 2: Run all tests**

Run: `cd webapp && node --test tests/*.test.js`
Expected: All tests pass (73 existing + new phone-validation + phone-manager + phone-utils).

- [ ] **Step 3: Run Biome lint + format**

Run: `cd webapp && ~/.local/bin/biome check --write .`
Expected: All files clean.

- [ ] **Step 4: Update `.claude/rules/webapp.md` project structure**

Update the project structure in `webapp.md` to reflect new files:

Add to `src/` section:
```
│   ├── phone-validation.js      # validatePhoneNumber, validateUsername, PHONE_LENGTHS
│   ├── phone-manager.js         # createPhoneManager — phone list state + business rules (add/remove/primary/dirty)
```

Update `src/utils/`:
```
│   └── utils/
│       ├── dom.js               # el(tag, className, text) helper
│       └── phone.js             # findCountry, formatPhone, assemblePhone, stripDialCode
```

Update `src/ui/screens/`:
```
│   │   ├── screens/
│   │   │   ├── edit.js          # Edit form screen — 8 contact fields + phone section + validation + dirty tracking
│   │   │   ├── edit-phones.js   # Phone section orchestrator — wires manager + list + sheet, dispatches change events
│   │   │   ├── load-error.js    # Load error screen (⚠️ icon + message + retry button)
│   │   │   └── success-overlay.js # Success overlay (green ✓ + text → 0.5s → close)
```

Update `src/ui/components/`:
```
│   │   └── components/
│   │       ├── field.js         # Text input field (label + input + error slot + showError/clearError)
│   │       ├── select-field.js  # Native <select> wrapper (label + select + chevron)
│   │       ├── phone-list.js    # Phone list section (rows + add button + event delegation + rerender)
│   │       ├── phone-sheet.js   # Bottom sheet for phone edit/add (validation + callbacks + toggles)
│   │       ├── toggle-row.js    # iOS-style toggle switch (extracted from phone-sheet)
│   │       ├── skeleton.js      # Shimmer loading skeleton (2-section layout)
│   │       └── toast.js         # Error toast (auto-hide, inline CSS injection)
```

Update `tests/`:
```
├── tests/
│   ├── mock.test.js
│   ├── i18n.test.js
│   ├── validation.test.js
│   ├── form-state.test.js
│   ├── api-client.test.js
│   ├── api-form.test.js
│   ├── load-error.test.js
│   ├── success-overlay.test.js
│   ├── phone-validation.test.js # Phone number + username validation rules
│   ├── phone-manager.test.js    # Phone manager state + business rules
│   └── phone-utils.test.js      # Shared phone utility functions
```

- [ ] **Step 5: Commit**

```
feat(webapp): W4 phone management — tests, docs, lint
```
