# W13: Add Contact Form (Create Mode) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mini App supports creating new contacts — trainee opens empty form from batch list, fills fields, POSTs to backend, contact is created and assigned.

**Architecture:** Reuse the existing edit form (`createEditScreen`) with a `mode` parameter (`"edit"` | `"create"`). Create mode mounts an empty form (no API fetch), uses `createContact()` POST instead of `updateForm()` PUT, and adds validation requiring name + at least one phone. No new screens or components — all changes branch on the `mode` flag.

**Tech Stack:** Vanilla JS (ESM), node:test, Telegram WebApp SDK

**Dependencies:** Backend `POST /api/webapp/contact` endpoint (Phase 84) must exist before create mode works end-to-end. Frontend can be built and tested independently.

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `webapp/src/i18n.js` | Modify | Add create mode texts to `TEXTS` and `ERRORS` |
| `webapp/src/api/form.js` | Modify | Add `createContact(data)` function |
| `webapp/app.js` | Modify | Detect `mode=create` URL param, mount empty form |
| `webapp/src/mount-form.js` | Modify | Accept `mode`, branch MainButton text + save flow |
| `webapp/src/ui/screens/edit.js` | Modify | Accept `mode`, branch navbar title + create-mode validation |
| `webapp/tests/i18n.test.js` | Modify | Assert new TEXTS + ERRORS keys |
| `webapp/tests/api-form.test.js` | Modify | Test `createContact` POST call |
| `docs/webapp/add-contact.md` | Create | Business logic spec for create mode |
| `docs/webapp/edit-form.md` | Modify | Add create mode section |
| `.claude/rules/webapp.md` | Modify | Update api/form.js description in project structure |

---

### Task 1: Add create mode i18n texts

**Files:**
- Modify: `webapp/src/i18n.js` (TEXTS + ERRORS objects)
- Modify: `webapp/tests/i18n.test.js`

- [ ] **Step 1: Write failing test — new TEXTS keys**

In `webapp/tests/i18n.test.js`, update the TEXTS test to include new keys:

```javascript
it("has all required keys", () => {
  const keys = ["main_button", "load_error", "retry", "save_error", "success", "create_button"];
  for (const key of keys) {
    assert.ok(key in TEXTS, `missing TEXTS.${key}`);
    assert.ok("ru" in TEXTS[key], `missing TEXTS.${key}.ru`);
    assert.ok("uz" in TEXTS[key], `missing TEXTS.${key}.uz`);
  }
});
```

Update the ERRORS test to include new keys:

```javascript
it("ERRORS has bilingual messages for all validation rules", () => {
  const keys = [
    "name_too_short",
    "name_too_long",
    "name_forbidden_chars",
    "name_mixed_alphabets",
    "name_too_many_words",
    "age_range",
    "height_range",
    "weight_range",
    "not_integer",
    "name_required",
    "phone_required_create",
  ];
  for (const key of keys) {
    assert.ok(key in ERRORS, `missing error: ${key}`);
    assert.ok(ERRORS[key].ru, `missing ru error for: ${key}`);
    assert.ok(ERRORS[key].uz, `missing uz error for: ${key}`);
  }
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd webapp && node --test tests/i18n.test.js`
Expected: FAIL — `missing TEXTS.create_button`, `missing error: name_required`

- [ ] **Step 3: Add i18n entries**

In `webapp/src/i18n.js`, add to `ERRORS` (after `not_integer`):

```javascript
  name_required: { ru: "Введите имя", uz: "Ismni kiriting" },
  phone_required_create: { ru: "Добавьте хотя бы один номер", uz: "Kamida bitta raqam qo'shing" },
```

Add to `TEXTS` (after `success`):

```javascript
  create_button: { ru: "Добавить анкету", uz: "Anketa qo'shish" },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd webapp && node --test tests/i18n.test.js`
Expected: PASS — all keys present

- [ ] **Step 5: Commit**

```bash
git add webapp/src/i18n.js webapp/tests/i18n.test.js
git commit -m "feat(webapp): add create mode i18n texts (W13)"
```

---

### Task 2: Add createContact API function

**Files:**
- Modify: `webapp/src/api/form.js`
- Modify: `webapp/tests/api-form.test.js`

- [ ] **Step 1: Write failing test**

In `webapp/tests/api-form.test.js`, add the import and test:

At the top, update the import:

```javascript
const { getForm, updateForm, createContact } = await import("../src/api/form.js");
```

Add test at the bottom:

```javascript
describe("createContact", () => {
  beforeEach(() => globalThis.fetch.mock.resetCalls());

  it("calls POST /contact with body", async () => {
    globalThis.fetch.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ contact_id: 99 }),
    }));

    const payload = { name: "Test", phones: [{ phone: "901234567", country_code: "UZ", is_primary: true, has_telegram: false, telegram_username: null, has_whatsapp: false }] };
    const result = await createContact(payload);

    const [url, opts] = globalThis.fetch.mock.calls[0].arguments;
    assert.match(url, /\/contact$/);
    assert.equal(opts.method, "POST");
    assert.equal(JSON.parse(opts.body).name, "Test");
    assert.equal(result.contact_id, 99);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd webapp && node --test tests/api-form.test.js`
Expected: FAIL — `createContact is not a function` or import error

- [ ] **Step 3: Implement createContact**

In `webapp/src/api/form.js`, add after `updateForm`:

```javascript
/**
 * Create a new contact with form data.
 * @param {Record<string, unknown>} data
 * @returns {Promise<{ contact_id: number }>}
 */
export function createContact(data) {
  return /** @type {Promise<{ contact_id: number }>} */ (
    apiCall("/contact", {
      method: "POST",
      body: JSON.stringify(data),
    })
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd webapp && node --test tests/api-form.test.js`
Expected: PASS — all 4 tests (getForm, updateForm, createContact)

- [ ] **Step 5: Commit**

```bash
git add webapp/src/api/form.js webapp/tests/api-form.test.js
git commit -m "feat(webapp): add createContact API function (W13)"
```

---

### Task 3: Create mode detection in app.js

**Files:**
- Modify: `webapp/app.js`

- [ ] **Step 1: Add EMPTY_FORM constant**

In `webapp/app.js`, add after the imports:

```javascript
/** Empty form data for create mode (no API fetch needed). */
const EMPTY_FORM = /** @type {import("./src/api/form.js").FormDataResponse} */ ({
  name: null,
  city: null,
  age: null,
  height: null,
  weight: null,
  children_count: null,
  cesarean_count: null,
  blood_type: null,
  phones: [],
});
```

- [ ] **Step 2: Add mode parsing and create mode branch**

Replace the boot section (section 5 + 6) in `webapp/app.js`. Change:

```javascript
// 5. Parse contact_id
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;

// 6. Boot — prefer embedded data over API fetch
const embeddedEl = document.getElementById("__DATA__");
/** @type {import("./src/api/form.js").FormDataResponse | null} */
let embeddedData = null;
if (embeddedEl) {
  try {
    embeddedData = JSON.parse(embeddedEl.textContent ?? "");
  } catch {
    embeddedData = null;
  }
}

if (embeddedData && contactId) {
  mountForm({ tg, nav, navContainer, contactId }, embeddedData);
} else if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm({ tg, nav, navContainer, contactId: 0 }, MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
}
```

To:

```javascript
// 5. Parse URL params
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;
const mode = params.get("mode");

// 6. Boot — create mode, embedded data, or API fetch
const embeddedEl = document.getElementById("__DATA__");
/** @type {import("./src/api/form.js").FormDataResponse | null} */
let embeddedData = null;
if (embeddedEl) {
  try {
    embeddedData = JSON.parse(embeddedEl.textContent ?? "");
  } catch {
    embeddedData = null;
  }
}

if (mode === "create") {
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "create" }, EMPTY_FORM);
} else if (embeddedData && contactId) {
  mountForm({ tg, nav, navContainer, contactId, mode: "edit" }, embeddedData);
} else if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "edit" }, MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
}
```

- [ ] **Step 3: Pass mode in loadAndMount**

In the `loadAndMount` function, change:

```javascript
mountForm({ tg, nav, navContainer, contactId: id }, data);
```

To:

```javascript
mountForm({ tg, nav, navContainer, contactId: id, mode: "edit" }, data);
```

- [ ] **Step 4: Verify all webapp tests still pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: PASS — no regressions (app.js is not unit tested; changes are integration-level)

- [ ] **Step 5: Commit**

```bash
git add webapp/app.js
git commit -m "feat(webapp): detect create mode from URL params (W13)"
```

---

### Task 4: mount-form.js — create mode save flow

**Files:**
- Modify: `webapp/src/mount-form.js`

- [ ] **Step 1: Update imports**

In `webapp/src/mount-form.js`, change the import:

```javascript
import { updateForm } from "./api/form.js";
```

To:

```javascript
import { createContact, updateForm } from "./api/form.js";
```

- [ ] **Step 2: Update function signature and destructuring**

Change:

```javascript
export function mountForm(deps, data) {
  const { tg, nav, navContainer, contactId } = deps;
```

To:

```javascript
/**
 * Mount the edit/create form as root nav screen with MainButton + BackButton wiring.
 * @param {object} deps
 * @param {typeof globalThis.Telegram.WebApp | undefined} deps.tg
 * @param {import("./nav.js").NavStack} deps.nav
 * @param {HTMLElement} deps.navContainer
 * @param {number} deps.contactId
 * @param {"edit" | "create"} [deps.mode]
 * @param {import("./api/form.js").FormDataResponse} data
 */
export function mountForm(deps, data) {
  const { tg, nav, navContainer, contactId, mode = "edit" } = deps;
  const isCreate = mode === "create";
```

- [ ] **Step 3: Pass mode to createEditScreen**

Change:

```javascript
    const screen = createEditScreen(data, {
      nav,
      onSave() {
```

To:

```javascript
    const screen = createEditScreen(data, {
      nav,
      mode,
      onSave() {
```

- [ ] **Step 4: Branch MainButton text**

Change:

```javascript
    if (tg) {
      tg.MainButton.setParams({ text: TEXTS.main_button[lang], is_visible: false });
```

To:

```javascript
    if (tg) {
      const mainBtnText = isCreate ? TEXTS.create_button[lang] : TEXTS.main_button[lang];
      tg.MainButton.setParams({ text: mainBtnText, is_visible: false });
```

- [ ] **Step 5: Branch save flow**

In the `save()` function, change:

```javascript
      try {
        await updateForm(contactId, screen.getFormData());
```

To:

```javascript
      try {
        if (isCreate) {
          await createContact(screen.getFormData());
        } else {
          await updateForm(contactId, screen.getFormData());
        }
```

- [ ] **Step 6: Verify all webapp tests pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: PASS — no regressions

- [ ] **Step 7: Commit**

```bash
git add webapp/src/mount-form.js
git commit -m "feat(webapp): branch save flow for create vs edit mode (W13)"
```

---

### Task 5: edit.js — create mode title + validation

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`

- [ ] **Step 1: Accept mode in options**

Change the function signature JSDoc and destructuring:

```javascript
/**
 * Create the edit form screen (iOS style).
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @param {{ nav: import("../../nav.js").NavStack, mode?: "edit" | "create", onPhoneTap?: (phone: PhoneData) => void | Promise<void>, onPhoneAdd?: () => void | Promise<void>, onSave?: () => void }} options
 * @returns {{ el: HTMLElement, validate: () => boolean, isDirty: () => boolean, getFormData: () => Record<string, unknown>, setDisabled: (disabled: boolean) => void, phoneManager: ReturnType<typeof import("../../phone-manager.js").createPhoneManager>, rerenderPhones: () => void, saveBtn: HTMLButtonElement, destroy: () => void }}
 */
export function createEditScreen(data, options) {
  const { nav, mode = "edit", onPhoneTap, onPhoneAdd, onSave } = options;
  const isCreate = mode === "create";
```

- [ ] **Step 2: Branch navbar title and save button text**

Change:

```javascript
  const navTitle = document.createElement("span");
  navTitle.className = "ios-navbar__title";
  navTitle.textContent = t("Редактирование", "Tahrirlash");
  const saveBtn = document.createElement("button");
  saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
  saveBtn.type = "button";
  saveBtn.textContent = t("Сохранить", "Saqlash");
```

To:

```javascript
  const navTitle = document.createElement("span");
  navTitle.className = "ios-navbar__title";
  navTitle.textContent = isCreate
    ? t("Добавить анкету", "Anketa qo'shish")
    : t("Редактирование", "Tahrirlash");
  const saveBtn = document.createElement("button");
  saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
  saveBtn.type = "button";
  saveBtn.textContent = isCreate
    ? t("Добавить", "Qo'shish")
    : t("Сохранить", "Saqlash");
```

- [ ] **Step 3: Add create-mode validation to `validate()`**

Replace the existing `validate()` function:

```javascript
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    section1.clearError();

    if (errors.length > 0) {
      const lang = getLang();
      section1.showError(ERRORS[errors[0].errorKey]?.[lang] ?? errors[0].errorKey);
      const first = textFields[errors[0].name];
      first.input.focus();
      requestAnimationFrame(() => {
        first.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
    }
    return errors.length === 0;
  }
```

With:

```javascript
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    const lang = getLang();
    section1.clearError();
    section3.clearError();

    // Text field format errors (invalid name, out-of-range numbers)
    if (errors.length > 0) {
      section1.showError(ERRORS[errors[0].errorKey]?.[lang] ?? errors[0].errorKey);
      const first = textFields[errors[0].name];
      first.input.focus();
      requestAnimationFrame(() => {
        first.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    // Create mode: name is required
    if (isCreate && !nameCell.input.value.trim()) {
      section1.showError(ERRORS.name_required[lang]);
      nameCell.input.focus();
      requestAnimationFrame(() => {
        nameCell.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    // Create mode: at least one phone
    if (isCreate && phoneManager.getPhones().length === 0) {
      section3.showError(ERRORS.phone_required_create[lang]);
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    return true;
  }
```

Note: the `section3` reference comes from the phone section destructuring that already exists in the function. It's a `createSection()` result and has `showError`/`clearError`.

- [ ] **Step 4: Verify all webapp tests pass**

Run: `cd webapp && node --test tests/*.test.js`
Expected: PASS — no regressions (edit.js has no unit tests; validation logic reuses existing `validateAll`)

- [ ] **Step 5: Commit**

```bash
git add webapp/src/ui/screens/edit.js
git commit -m "feat(webapp): create mode title + validation in edit screen (W13)"
```

---

### Task 6: Spec files and rules update

**Files:**
- Create: `docs/webapp/add-contact.md`
- Modify: `docs/webapp/edit-form.md`
- Modify: `.claude/rules/webapp.md`

- [ ] **Step 1: Create add-contact.md spec**

Write `docs/webapp/add-contact.md`:

```markdown
# Add Contact — Business Logic Spec

Mini App form for creating new contacts from the batch list.

## Entry point
- Trainee taps "➕ Добавить анкету" / "➕ Anketa qo'shish" button in batch list
- Button opens Mini App via `WebAppInfo(url="{webapp_url}?mode=create")`
- No `contact_id` in URL — form opens empty

## URL params
- `mode=create` — triggers create mode (no API fetch, empty form)
- No `contact_id` — not needed, contact doesn't exist yet

## Form behavior
- Same form layout as edit mode: 3 sections (Personal Info, Details, Phones)
- All fields start empty (null/no selection)
- Phone list starts empty — "Добавить телефон" button visible

## Titles and buttons
- Navbar title: "Добавить анкету" / "Anketa qo'shish"
- Navbar save button: "Добавить" / "Qo'shish"
- MainButton text: "Добавить анкету" / "Anketa qo'shish"
- MainButton hidden until form has any data (dirty tracking — same as edit)

## Validation (stricter than edit mode)
- **Name required**: must be filled (3+ chars). Error: "Введите имя" / "Ismni kiriting"
- **At least one phone required**: cannot create a contact without a phone number for Unitalk. Error below phone section: "Добавьте хотя бы один номер" / "Kamida bitta raqam qo'shing"
- All other validation rules same as edit mode (name format, numeric ranges, phone format)

## Save flow
- MainButton click → full validation → if errors: highlight, don't submit
- If valid: `POST /api/webapp/contact` with form data + phones
- Auth: same `Authorization: tma {initData}` header
- On success: green checkmark overlay "Сохранено" / "Saqlandi" for 0.5s → close Mini App (same overlay as edit mode)
- On error: red toast "Не удалось сохранить, попробуйте ещё раз" / "Saqlab bo'lmadi, qayta urinib ko'ring" (same as edit)

## Backend contract (Phase 84)
- `POST /api/webapp/contact` — creates contact in `contacts` + `contact_phones`
- Request body: same structure as PUT form update (`name`, `city`, `age`, `height`, `weight`, `children_count`, `cesarean_count`, `blood_type`, `phones[]`)
- Auth: `get_telegram_user` from initData — `assigned_to = user.id`
- Sets `disposition = manually_added` on the new contact
- Returns `{ contact_id: number }`

## Error handling
- 401 (expired session) → alert "Session expired" → close
- 422 (validation error) → toast with error detail
- Network error → toast with generic error message
- Same pattern as edit mode error handling
```

- [ ] **Step 2: Update edit-form.md with create mode section**

At the end of `docs/webapp/edit-form.md`, before "## Future optimization", add:

```markdown
## Create mode (W13)
The same form supports creating new contacts. See `docs/webapp/add-contact.md` for the full spec.
Key differences from edit mode:
- URL: `/webapp?mode=create` (no `contact_id`)
- No API fetch on load — empty form mounted directly
- Name required (edit mode: optional)
- At least one phone required (edit mode: phones already exist from DB)
- Save: `POST /api/webapp/contact` instead of `PUT /api/webapp/form/{id}`
- Navbar title: "Добавить анкету" instead of "Редактирование"
- MainButton: "Добавить анкету" instead of "Обновить"
```

- [ ] **Step 3: Update webapp.md project structure**

In `.claude/rules/webapp.md`, update the `api/form.js` description:

Change:
```
│   │   ├── form.js              # getForm(id), updateForm(id, data) — typed API calls to /form/{id}
```

To:
```
│   │   ├── form.js              # getForm(id), updateForm(id, data), createContact(data) — typed API calls
```

- [ ] **Step 4: Commit**

```bash
git add docs/webapp/add-contact.md docs/webapp/edit-form.md .claude/rules/webapp.md
git commit -m "docs(webapp): add-contact spec + edit-form create mode section (W13)"
```

---

## Self-Review Checklist

### Spec coverage
| W13 Requirement | Task |
|---|---|
| Create mode in app.js — detect URL without contact_id | Task 3 |
| Skip getForm() fetch, mount empty form | Task 3 (EMPTY_FORM constant) |
| "Добавить анкету" as title and MainButton text | Task 4 (MainButton), Task 5 (navbar) |
| `api/form.js` — `createContact(data)` POST | Task 2 |
| mount-form.js — create vs edit save flow | Task 4 |
| Same validation + name + phone required for create | Task 5 |
| Tests for create mode | Tasks 1, 2 (unit tests) |
| Rules update: webapp.md project structure | Task 6 |
| Spec create: add-contact.md | Task 6 |
| Spec update: edit-form.md | Task 6 |

### Placeholder scan
No "TBD", "TODO", "implement later", or "similar to Task N" found. All code blocks are complete.

### Type consistency
- `mode: "edit" | "create"` — consistent across app.js, mount-form.js, edit.js
- `createContact(data)` — same `Record<string, unknown>` param type as `updateForm`
- `EMPTY_FORM` typed as `FormDataResponse` — matches mount-form.js `data` parameter
- `TEXTS.create_button` / `ERRORS.name_required` / `ERRORS.phone_required_create` — consistent key names across i18n.js and edit.js
