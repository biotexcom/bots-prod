# W2: Validation + i18n — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add on-blur and on-submit field validation with bilingual error messages, dirty tracking, and form state management to the edit form.

**Architecture:** Pure validation rules in `validation.js` (no DOM, no i18n). Field components expose `showError()`/`clearError()` API. `edit.js` wires validation via event delegation (focusout/input on the form container). Dirty tracking compares current values to initial snapshot. i18n error messages already exist in `i18n.js` ERRORS from W1.

**Tech Stack:** Vanilla JS (ESM), node:test for testing

---

## File map

| Action | File | Purpose |
|--------|------|---------|
| Create | `webapp/src/validation.js` | Pure validation functions — returns error keys, no DOM |
| Create | `webapp/tests/validation.test.js` | Comprehensive tests for all validation rules |
| Create | `webapp/tests/form-state.test.js` | Tests for dirty tracking and getFormData |
| Modify | `webapp/src/ui/components/field.js` | Add `showError(msg)`, `clearError()` methods |
| Modify | `webapp/src/ui/screens/edit.js` | Wire validation, dirty tracking, getFormData, disabled state |
| Modify | `webapp/css/form.css` | Add `.field-input.invalid` border style |

## Key design decisions

1. **Validation returns error keys, not messages.** `validateField("name", "Му")` returns `"name_too_short"`, not `"Минимум 3 символа"`. The caller resolves via `ERRORS[key][getLang()]`. This keeps validation pure and testable.

2. **Event delegation, not per-field listeners.** One `focusout` and one `input` listener on the form container. Fewer listeners, automatic cleanup via AbortController.

3. **Validate on blur, clear on input.** Per mobile-form-ux skill: show errors when user leaves field, clear as soon as they start fixing. `focusout` bubbles (unlike `blur`), `input` fires on every keystroke.

4. **Selects have no validation.** Per spec: "no validation errors possible — select from list only."

5. **Dirty tracking uses string comparison.** Snapshot initial values as strings, compare with current `input.value`/`select.value`. Simple and reliable.

---

### Task 1: Validation rules module (TDD)

**Files:**
- Create: `webapp/tests/validation.test.js`
- Create: `webapp/src/validation.js`

- [ ] **Step 1: Write failing tests for name validation**

```javascript
// webapp/tests/validation.test.js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { validateField } from "../src/validation.js";

describe("validateField — name", () => {
  it("returns null for empty (not required)", () => {
    assert.equal(validateField("name", ""), null);
  });

  it("returns null for valid Cyrillic name", () => {
    assert.equal(validateField("name", "Мухаббатхон"), null);
  });

  it("returns null for valid Latin name", () => {
    assert.equal(validateField("name", "Muhabbatxon"), null);
  });

  it("returns null for 3-word name", () => {
    assert.equal(validateField("name", "Мухаббатхон Абдурахманова Ботировна"), null);
  });

  it("returns name_too_short for < 3 chars", () => {
    assert.equal(validateField("name", "Му"), "name_too_short");
  });

  it("returns name_too_long for > 100 chars", () => {
    assert.equal(validateField("name", "А".repeat(101)), "name_too_long");
  });

  it("returns name_forbidden_chars for digits", () => {
    assert.equal(validateField("name", "Мухаб123"), "name_forbidden_chars");
  });

  it("returns name_forbidden_chars for dots", () => {
    assert.equal(validateField("name", "Мухаббатхон А."), "name_forbidden_chars");
  });

  it("returns name_mixed_alphabets for mixed Cyrillic+Latin", () => {
    assert.equal(validateField("name", "Мухаббатхон Abduraxmanova"), "name_mixed_alphabets");
  });

  it("returns name_too_many_words for 4+ words", () => {
    assert.equal(
      validateField("name", "Мухаббатхон Абдурахманова Ботировна Кызы"),
      "name_too_many_words",
    );
  });

  it("trims spaces before validation", () => {
    assert.equal(validateField("name", "  Мухаббатхон  "), null);
  });

  it("handles single space (empty after trim)", () => {
    assert.equal(validateField("name", "   "), null);
  });
});
```

- [ ] **Step 2: Write failing tests for numeric field validation**

Append to `webapp/tests/validation.test.js`:

```javascript
describe("validateField — age", () => {
  it("returns null for empty (not required)", () => {
    assert.equal(validateField("age", ""), null);
  });

  it("returns null for valid age", () => {
    assert.equal(validateField("age", "28"), null);
  });

  it("returns null for 0", () => {
    assert.equal(validateField("age", "0"), null);
  });

  it("returns null for 100", () => {
    assert.equal(validateField("age", "100"), null);
  });

  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("age", "abc"), "not_integer");
  });

  it("returns not_integer for decimal", () => {
    assert.equal(validateField("age", "28.5"), "not_integer");
  });

  it("returns age_range for > 100", () => {
    assert.equal(validateField("age", "101"), "age_range");
  });

  it("returns age_range for negative", () => {
    assert.equal(validateField("age", "-1"), "age_range");
  });
});

describe("validateField — height", () => {
  it("returns null for valid height", () => {
    assert.equal(validateField("height", "165"), null);
  });

  it("returns height_range for > 250", () => {
    assert.equal(validateField("height", "251"), "height_range");
  });

  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("height", "tall"), "not_integer");
  });
});

describe("validateField — weight", () => {
  it("returns null for valid weight", () => {
    assert.equal(validateField("weight", "55"), null);
  });

  it("returns weight_range for > 200", () => {
    assert.equal(validateField("weight", "201"), "weight_range");
  });

  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("weight", "heavy"), "not_integer");
  });
});

describe("validateField — unknown field", () => {
  it("returns null for fields without validation rules", () => {
    assert.equal(validateField("city", "Ташкент"), null);
    assert.equal(validateField("blood_type", "II+"), null);
    assert.equal(validateField("children_count", "2"), null);
  });
});
```

- [ ] **Step 3: Write failing tests for validateAll**

Append to `webapp/tests/validation.test.js`:

```javascript
import { validateAll } from "../src/validation.js";

describe("validateAll", () => {
  it("returns empty array when all valid", () => {
    const fields = { name: "Мухаббатхон", age: "28", height: "165", weight: "55" };
    assert.deepEqual(validateAll(fields), []);
  });

  it("returns errors for invalid fields", () => {
    const fields = { name: "Му", age: "abc", height: "", weight: "" };
    const errors = validateAll(fields);
    assert.equal(errors.length, 2);
    assert.deepEqual(errors[0], { name: "name", errorKey: "name_too_short" });
    assert.deepEqual(errors[1], { name: "age", errorKey: "not_integer" });
  });

  it("skips fields not in input", () => {
    const fields = { name: "Мухаббатхон" };
    assert.deepEqual(validateAll(fields), []);
  });
});
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `cd webapp && node --test tests/validation.test.js`
Expected: All tests FAIL (module not found)

- [ ] **Step 5: Implement validation.js**

```javascript
// webapp/src/validation.js
// @ts-check

const CYRILLIC = /[а-яёА-ЯЁ]/;
const LATIN = /[a-zA-Z]/;
const LETTERS_AND_SPACES = /^[a-zA-Zа-яёА-ЯЁ\s]+$/;

/**
 * Validate a name field value.
 * @param {string} value — trimmed input
 * @returns {string | null} — error key or null
 */
function validateName(value) {
  if (value === "") return null;
  if (value.length < 3) return "name_too_short";
  if (value.length > 100) return "name_too_long";
  if (!LETTERS_AND_SPACES.test(value)) return "name_forbidden_chars";
  if (CYRILLIC.test(value) && LATIN.test(value)) return "name_mixed_alphabets";
  const words = value.split(/\s+/).filter(Boolean);
  if (words.length > 3) return "name_too_many_words";
  return null;
}

/**
 * Validate an integer field value within a range.
 * @param {string} value — raw input
 * @param {number} min
 * @param {number} max
 * @param {string} rangeKey — error key for out-of-range
 * @returns {string | null}
 */
function validateInteger(value, min, max, rangeKey) {
  if (value === "") return null;
  if (!/^\d+$/.test(value)) return "not_integer";
  const n = Number(value);
  if (n < min || n > max) return rangeKey;
  return null;
}

/** @type {Record<string, (value: string) => string | null>} */
const RULES = {
  name: validateName,
  age: (v) => validateInteger(v, 0, 100, "age_range"),
  height: (v) => validateInteger(v, 0, 250, "height_range"),
  weight: (v) => validateInteger(v, 0, 200, "weight_range"),
};

/**
 * Validate a single field.
 * @param {string} name — field name
 * @param {string} value — raw input value
 * @returns {string | null} — error key from ERRORS or null
 */
export function validateField(name, value) {
  const rule = RULES[name];
  if (!rule) return null;
  const trimmed = name === "name" ? value.trim() : value;
  return rule(trimmed);
}

/**
 * Validate all fields. Returns array of errors (empty = valid).
 * @param {Record<string, string>} fields — { name: value, ... }
 * @returns {{ name: string, errorKey: string }[]}
 */
export function validateAll(fields) {
  /** @type {{ name: string, errorKey: string }[]} */
  const errors = [];
  for (const [name, value] of Object.entries(fields)) {
    const errorKey = validateField(name, value);
    if (errorKey) errors.push({ name, errorKey });
  }
  return errors;
}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd webapp && node --test tests/validation.test.js`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add webapp/src/validation.js webapp/tests/validation.test.js
git commit -m "feat(webapp): add validation rules module with tests (W2)"
```

---

### Task 2: Field component error display API

**Files:**
- Modify: `webapp/src/ui/components/field.js`
- Modify: `webapp/css/form.css`

- [ ] **Step 1: Add showError/clearError to field.js**

In `webapp/src/ui/components/field.js`, replace the return block (lines 52-61) with:

```javascript
  /** @param {string} msg */
  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = false;
    input.setAttribute("aria-invalid", "true");
    input.classList.add("invalid");
  }

  function clearError() {
    errorEl.textContent = "";
    errorEl.hidden = true;
    input.removeAttribute("aria-invalid");
    input.classList.remove("invalid");
  }

  return {
    el: wrapper,
    input,
    showError,
    clearError,
    destroy() {
      controller.abort();
    },
  };
```

- [ ] **Step 2: Add invalid input CSS to form.css**

Append to `webapp/css/form.css`:

```css
.field-input.invalid {
  color: var(--destructive);
}
```

- [ ] **Step 3: Verify existing tests still pass**

Run: `cd webapp && node --test tests/`
Expected: All existing tests PASS

- [ ] **Step 4: Commit**

```bash
git add webapp/src/ui/components/field.js webapp/css/form.css
git commit -m "feat(webapp): add showError/clearError API to field component (W2)"
```

---

### Task 3: Wire blur and input validation in edit.js

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`

- [ ] **Step 1: Add imports for validation and i18n**

At the top of `webapp/src/ui/screens/edit.js`, add:

```javascript
import { ERRORS, getLang } from "../../i18n.js";
import { validateField } from "../../validation.js";
```

- [ ] **Step 2: Build text field map after field creation**

After all fields are created (after line 108 `formBody.appendChild(fieldsGroup)`), add:

```javascript
  /** @type {Record<string, ReturnType<typeof createField>>} */
  const textFields = { name: nameField, age: ageField, height: heightField, weight: weightField };
```

- [ ] **Step 3: Add AbortController for form-level listeners**

Near the top of `createEditScreen`, add:

```javascript
  const controller = new AbortController();
```

- [ ] **Step 4: Wire focusout validation via event delegation**

After `container.appendChild(formBody)` (line 121), add:

```javascript
  // Validate on blur — show error when user leaves a text field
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

  // Clear error on input — re-validate while user types to clear error
  formBody.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field || !input.classList.contains("invalid")) return;
      const errorKey = validateField(input.name, input.value);
      if (!errorKey) field.clearError();
    },
    { signal: controller.signal },
  );
```

- [ ] **Step 5: Add controller.abort() to destroy**

Update the `destroy()` function:

```javascript
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
      currentSheet?.destroy();
      currentSheet?.el.remove();
      currentSheet?.overlay.remove();
    },
```

- [ ] **Step 6: Test manually in browser**

Open `http://localhost:8080`, type "Му" in name field, tab away. Verify red error text appears: "Минимум 3 символа". Type more chars — verify error clears.

- [ ] **Step 7: Commit**

```bash
git add webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): wire blur/input validation on text fields (W2)"
```

---

### Task 4: Submit validation (validateAll + focus first invalid)

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`

- [ ] **Step 1: Add validateAll import**

Update the import in `edit.js`:

```javascript
import { validateAll, validateField } from "../../validation.js";
```

- [ ] **Step 2: Add validate() function inside createEditScreen**

After the input event listener block, add:

```javascript
  /**
   * Validate all text fields. Shows errors, focuses first invalid.
   * @returns {boolean} — true if all valid
   */
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);

    // Clear all previous errors first
    for (const field of Object.values(textFields)) {
      field.clearError();
    }

    // Show new errors
    const lang = getLang();
    for (const { name, errorKey } of errors) {
      const field = textFields[name];
      field.showError(ERRORS[errorKey]?.[lang] ?? errorKey);
    }

    // Focus first invalid field
    if (errors.length > 0) {
      const firstField = textFields[errors[0].name];
      firstField.input.focus();
      firstField.input.scrollIntoView({ behavior: "smooth", block: "center" });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
    }

    return errors.length === 0;
  }
```

- [ ] **Step 3: Expose validate in return object**

Update the return:

```javascript
  return {
    el: container,
    validate,
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
      currentSheet?.destroy();
      currentSheet?.el.remove();
      currentSheet?.overlay.remove();
    },
  };
```

- [ ] **Step 4: Test manually in browser**

Open browser console, run: `document.querySelector('[name="name"]').value = "Му"`. Call validate manually or blur the field. Verify all errors show and first invalid field is focused.

- [ ] **Step 5: Commit**

```bash
git add webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): add validateAll with focus-first-invalid (W2)"
```

---

### Task 5: Dirty tracking + getFormData

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`
- Create: `webapp/tests/form-state.test.js`

- [ ] **Step 1: Write tests for dirty tracking**

```javascript
// webapp/tests/form-state.test.js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { createDirtyTracker } from "../src/form-tracker.js";

describe("createDirtyTracker", () => {
  it("not dirty when values match initial", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Тест", age: "28" }), false);
  });

  it("dirty when a value changes", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Новое", age: "28" }), true);
  });

  it("not dirty when value changed back to original", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Тест", age: "28" }), false);
  });

  it("dirty when any field changes", () => {
    const tracker = createDirtyTracker({ name: "", age: "", city: "" });
    assert.equal(tracker.isDirty({ name: "", age: "25", city: "" }), true);
  });

  it("getChanges returns only changed fields", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28", city: "Ташкент" });
    const changes = tracker.getChanges({ name: "Новое", age: "28", city: "Ташкент" });
    assert.deepEqual(changes, { name: "Новое" });
  });

  it("getChanges returns empty when no changes", () => {
    const tracker = createDirtyTracker({ name: "Тест" });
    const changes = tracker.getChanges({ name: "Тест" });
    assert.deepEqual(changes, {});
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd webapp && node --test tests/form-state.test.js`
Expected: FAIL (module not found)

- [ ] **Step 3: Implement form-tracker.js**

```javascript
// webapp/src/form-tracker.js
// @ts-check

/**
 * Create a dirty tracker that compares current values against initial snapshot.
 * @param {Record<string, string>} initial — snapshot of initial form values
 */
export function createDirtyTracker(initial) {
  /** @type {Record<string, string>} */
  const snapshot = { ...initial };

  return {
    /**
     * Check if any value differs from initial.
     * @param {Record<string, string>} current
     * @returns {boolean}
     */
    isDirty(current) {
      for (const key of Object.keys(snapshot)) {
        if ((current[key] ?? "") !== snapshot[key]) return true;
      }
      return false;
    },

    /**
     * Get only changed fields.
     * @param {Record<string, string>} current
     * @returns {Record<string, string>}
     */
    getChanges(current) {
      /** @type {Record<string, string>} */
      const changes = {};
      for (const key of Object.keys(snapshot)) {
        if ((current[key] ?? "") !== snapshot[key]) {
          changes[key] = current[key] ?? "";
        }
      }
      return changes;
    },
  };
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd webapp && node --test tests/form-state.test.js`
Expected: All tests PASS

- [ ] **Step 5: Integrate dirty tracker into edit.js**

Import at top of `edit.js`:

```javascript
import { createDirtyTracker } from "../../form-tracker.js";
```

After field creation, add initial values snapshot and tracker:

```javascript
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
```

Add `getCurrentValues` and `getFormData` helpers:

```javascript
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

  function isDirty() {
    return dirtyTracker.isDirty(getCurrentValues());
  }

  /**
   * Get form data for API submission (W3).
   * Converts numeric strings to numbers, empty strings to null.
   */
  function getFormData() {
    const v = getCurrentValues();
    return {
      name: v.name.trim() || null,
      city: v.city || null,
      age: v.age ? Number(v.age) : null,
      height: v.height ? Number(v.height) : null,
      weight: v.weight ? Number(v.weight) : null,
      children_count: v.children_count ? Number(v.children_count) : null,
      cesarean_count: v.cesarean_count ? Number(v.cesarean_count) : null,
      blood_type: v.blood_type || null,
    };
  }

  /** @param {boolean} disabled */
  function setDisabled(disabled) {
    if (disabled) {
      formBody.classList.add("form-disabled");
    } else {
      formBody.classList.remove("form-disabled");
    }
  }
```

Update the return object:

```javascript
  return {
    el: container,
    validate,
    isDirty,
    getFormData,
    setDisabled,
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
      currentSheet?.destroy();
      currentSheet?.el.remove();
      currentSheet?.overlay.remove();
    },
  };
```

- [ ] **Step 6: Run all tests**

Run: `cd webapp && node --test tests/`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add webapp/src/form-tracker.js webapp/tests/form-state.test.js webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): add dirty tracking and getFormData (W2)"
```

---

### Task 6: Title Case transform for name field

**Files:**
- Modify: `webapp/src/validation.js`
- Modify: `webapp/tests/validation.test.js`

Per spec: "Auto Title Case on save: each word capitalized (`мухаббатхон абдурахманова` → `Мухаббатхон Абдурахманова`)"

- [ ] **Step 1: Write tests for toTitleCase**

Append to `webapp/tests/validation.test.js`:

```javascript
import { toTitleCase } from "../src/validation.js";

describe("toTitleCase", () => {
  it("capitalizes each word", () => {
    assert.equal(toTitleCase("мухаббатхон абдурахманова"), "Мухаббатхон Абдурахманова");
  });

  it("handles single word", () => {
    assert.equal(toTitleCase("мухаббатхон"), "Мухаббатхон");
  });

  it("handles already capitalized", () => {
    assert.equal(toTitleCase("Мухаббатхон"), "Мухаббатхон");
  });

  it("handles Latin", () => {
    assert.equal(toTitleCase("muhabbatxon abduraxmanova"), "Muhabbatxon Abduraxmanova");
  });

  it("handles extra spaces", () => {
    assert.equal(toTitleCase("  мухаббатхон  абдурахманова  "), "Мухаббатхон Абдурахманова");
  });

  it("handles empty string", () => {
    assert.equal(toTitleCase(""), "");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd webapp && node --test tests/validation.test.js`
Expected: FAIL (toTitleCase not exported)

- [ ] **Step 3: Implement toTitleCase in validation.js**

Add to `webapp/src/validation.js`:

```javascript
/**
 * Title Case: capitalize first letter of each word, collapse spaces.
 * @param {string} value
 * @returns {string}
 */
export function toTitleCase(value) {
  return value
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(" ");
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd webapp && node --test tests/validation.test.js`
Expected: All tests PASS

- [ ] **Step 5: Wire toTitleCase into getFormData in edit.js**

Update the `name` line in `getFormData()`:

```javascript
import { toTitleCase } from "../../validation.js";
```

```javascript
      name: v.name.trim() ? toTitleCase(v.name) : null,
```

- [ ] **Step 6: Commit**

```bash
git add webapp/src/validation.js webapp/tests/validation.test.js webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): add toTitleCase transform for name field (W2)"
```

---

### Task 7: Update project structure + spec

**Files:**
- Modify: `.claude/rules/webapp.md` — add new files to project structure
- Modify: `docs/webapp/edit-form.md` — note W2 implementation status

- [ ] **Step 1: Update webapp.md project structure**

Add to the file tree in `.claude/rules/webapp.md`:

```
│   ├── validation.js            # Pure validation rules (name, age, height, weight)
│   ├── form-tracker.js          # Dirty tracking — compares current vs initial values
```

Under `tests/`:
```
    ├── validation.test.js       # Validation rules: name, numeric, validateAll, toTitleCase
    └── form-state.test.js       # Dirty tracking: isDirty, getChanges
```

- [ ] **Step 2: Run all tests to confirm nothing is broken**

Run: `cd webapp && node --test tests/`
Expected: All tests PASS

- [ ] **Step 3: Run Biome lint**

Run: `~/.local/bin/biome check webapp/src/ webapp/tests/ --write`
Expected: Clean or auto-fixed

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/webapp.md docs/webapp/edit-form.md
git commit -m "docs: update webapp structure and spec for W2"
```
