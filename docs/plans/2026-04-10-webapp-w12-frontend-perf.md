# W12: Frontend Performance — Code Splitting + Embedded Data Support

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Faster initial render via code splitting (defer parse/compile of unused modules), client-side support for server-embedded data, and navbar save button disabled until form is dirty.

**Architecture:** Dynamic `import()` for push screens not needed at initial render (phone-edit, success-overlay, toast, load-error). Embedded data support reads `<script id="__DATA__">` from HTML to skip API fetch. Save button starts disabled, enabled via existing `checkDirty()` mechanism.

**Tech Stack:** Vanilla JS (ESM), CSS, node:test

---

### Task 1: Embedded data marker in index.html

**Files:**
- Modify: `webapp/index.html`

- [ ] **Step 1: Add `<!--__DATA__-->` marker to index.html**

Add the marker in `<head>` after the critical CSS `<style>` block and before the full CSS `<link>`. This is where the backend (Phase 81) will inject `<script id="__DATA__">`.

In `webapp/index.html`, after the closing `</style>` tag (line ~27) and before the full CSS link, add:

```html
  <!--__DATA__-->
```

The full `<head>` section should now have this order:
1. `<meta>` tags
2. `<link rel="preconnect" href="https://telegram.org">`
3. `<style>` (critical CSS)
4. `<!--__DATA__-->` (marker for server-side injection)
5. `<link rel="stylesheet" href="css/ios.css" media="print" ...>` (async full CSS)
6. `<script src="telegram-web-app.js">` (Telegram SDK)
7. `<link rel="modulepreload">` tags
8. `<script type="module" src="app.js">`

- [ ] **Step 2: Remove code-split modules from modulepreload**

Remove these `<link rel="modulepreload">` lines from `index.html` — they will be loaded on demand via dynamic `import()`:

```
src/ui/screens/phone-edit.js
src/ui/screens/phone-edit-actions.js
src/ui/screens/phone-edit-messaging.js
src/ui/screens/success-overlay.js
src/ui/screens/load-error.js
src/ui/components/ios-toast.js
```

Keep all other modulepreload links (they are needed at initial render).

- [ ] **Step 3: Commit**

```
git add webapp/index.html
git commit -m "feat(webapp): add data embedding marker, remove code-split modulepreloads"
```

---

### Task 2: Embedded data check in app.js

**Files:**
- Modify: `webapp/app.js`
- Test: `webapp/tests/app-boot.test.js` (new)

- [ ] **Step 0: Add getElementById to DOM shim**

In `webapp/tests/helpers/dom-shim.js`, add `getElementById` to the `globalThis.document` object inside `setupDom()`. Find the object literal starting with `globalThis.document = /** @type {any} */ ({` and add:

```javascript
/** @param {string} id @returns {any} */
getElementById(id) {
  /** @param {any} node @returns {any} */
  function walk(node) {
    if (node.id === id) return node;
    for (const child of node.children || []) {
      const found = walk(child);
      if (found) return found;
    }
    return null;
  }
  return walk(body);
},
```

- [ ] **Step 1: Write the test for embedded data path**

Create `webapp/tests/app-boot.test.js`:

```javascript
// @ts-check
import { describe, test } from "node:test";
import assert from "node:assert/strict";
import { setupDom } from "./helpers/dom-shim.js";

/**
 * Extract embedded data from #__DATA__ script tag.
 * Mirrors the logic in app.js boot section.
 * @returns {object | null}
 */
function parseEmbeddedData() {
  const el = document.getElementById("__DATA__");
  if (!el) return null;
  try {
    return JSON.parse(el.textContent ?? "");
  } catch {
    return null;
  }
}

describe("parseEmbeddedData", () => {
  test("returns parsed object when #__DATA__ has valid JSON", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = '{"name":"Test","city":"tashkent","age":25,"phones":[]}';
    document.body.appendChild(script);

    const result = parseEmbeddedData();
    assert.deepEqual(result, { name: "Test", city: "tashkent", age: 25, phones: [] });
  });

  test("returns null when #__DATA__ element is missing", () => {
    setupDom(); // fresh DOM, no #__DATA__
    assert.equal(parseEmbeddedData(), null);
  });

  test("returns null when #__DATA__ has invalid JSON", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = "not valid json";
    document.body.appendChild(script);

    assert.equal(parseEmbeddedData(), null);
  });

  test("returns null when #__DATA__ has empty textContent", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = "";
    document.body.appendChild(script);

    assert.equal(parseEmbeddedData(), null);
  });
});
```

- [ ] **Step 2: Run test to verify it passes**

Run: `node --test webapp/tests/app-boot.test.js`
Expected: 3 tests PASS

- [ ] **Step 3: Add embedded data check to app.js**

In `webapp/app.js`, replace the boot section (lines 66-73):

```javascript
// Was:
if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm({ tg, nav, navContainer, contactId: 0 }, MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
}
```

Replace with:

```javascript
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

- [ ] **Step 4: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: All pass (315 existing + 3 new)

- [ ] **Step 5: Commit**

```
git add webapp/app.js webapp/tests/app-boot.test.js
git commit -m "feat(webapp): support embedded form data, skip API fetch when present"
```

---

### Task 3: Code splitting in mount-form.js

**Files:**
- Modify: `webapp/src/mount-form.js`

- [ ] **Step 1: Convert static imports to dynamic**

In `webapp/src/mount-form.js`, remove these three static imports from the top:

```javascript
// REMOVE these lines:
import { createToast } from "./ui/components/ios-toast.js";
import { pushPhoneEdit } from "./ui/screens/phone-edit.js";
import { createSuccessOverlay } from "./ui/screens/success-overlay.js";
```

- [ ] **Step 2: Add dynamic import for pushPhoneEdit**

In the `onPhoneTap` callback (~line 35), replace:

```javascript
onPhoneTap(phone) {
  pushPhoneEdit(nav, {
```

with:

```javascript
async onPhoneTap(phone) {
  const { pushPhoneEdit } = await import("./ui/screens/phone-edit.js");
  pushPhoneEdit(nav, {
```

Do the same for `onPhoneAdd` callback (~line 53):

```javascript
async onPhoneAdd() {
  const { pushPhoneEdit } = await import("./ui/screens/phone-edit.js");
  pushPhoneEdit(nav, {
```

- [ ] **Step 3: Add dynamic import for success overlay and toast in save()**

In the `save()` function (~line 119), replace:

```javascript
async function save() {
  screen.setDisabled(true);
  if (tg) {
    tg.MainButton.showProgress(false);
    tg.BackButton.hide();
  }

  try {
    await updateForm(contactId, screen.getFormData());
    tg?.HapticFeedback?.notificationOccurred("success");
    activeOverlay = createSuccessOverlay(() => tg?.close());
    document.body.appendChild(activeOverlay.el);
  } catch {
    screen.setDisabled(false);
    if (tg) {
      tg.MainButton.hideProgress();
      tg.MainButton.show();
      tg.BackButton.show();
    }
    activeToast?.destroy();
    activeToast = createToast(TEXTS.save_error[lang]);
  }
}
```

with:

```javascript
async function save() {
  screen.setDisabled(true);
  if (tg) {
    tg.MainButton.showProgress(false);
    tg.BackButton.hide();
  }

  try {
    await updateForm(contactId, screen.getFormData());
    tg?.HapticFeedback?.notificationOccurred("success");
    const { createSuccessOverlay } = await import("./ui/screens/success-overlay.js");
    activeOverlay = createSuccessOverlay(() => tg?.close());
    document.body.appendChild(activeOverlay.el);
  } catch {
    screen.setDisabled(false);
    if (tg) {
      tg.MainButton.hideProgress();
      tg.MainButton.show();
      tg.BackButton.show();
    }
    activeToast?.destroy();
    const { createToast } = await import("./ui/components/ios-toast.js");
    activeToast = createToast(TEXTS.save_error[lang]);
  }
}
```

- [ ] **Step 4: Update JSDoc types in edit.js for async callbacks**

In `webapp/src/ui/screens/edit.js`, update the `@param` JSDoc for `options` (~line 20) to allow async callbacks:

```javascript
// Was:
 * @param {{ nav: import("../../nav.js").NavStack, onPhoneTap?: (phone: PhoneData) => void, onPhoneAdd?: () => void, onSave?: () => void }} options

// Replace with:
 * @param {{ nav: import("../../nav.js").NavStack, onPhoneTap?: (phone: PhoneData) => void | Promise<void>, onPhoneAdd?: () => void | Promise<void>, onSave?: () => void }} options
```

- [ ] **Step 5: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: All pass

- [ ] **Step 6: Commit**

```
git add webapp/src/mount-form.js webapp/src/ui/screens/edit.js
git commit -m "perf(webapp): code-split phone-edit, success-overlay, toast via dynamic import"
```

---

### Task 4: Code splitting in app.js

**Files:**
- Modify: `webapp/app.js`

- [ ] **Step 1: Convert load-error to dynamic import**

In `webapp/app.js`, remove the static import:

```javascript
// REMOVE this line:
import { createLoadError } from "./src/ui/screens/load-error.js";
```

- [ ] **Step 2: Update showLoadError to use dynamic import**

Replace the `showLoadError` function:

```javascript
function showLoadError(id) {
  nav.push("error", (screenEl) => {
    const errorScreen = createLoadError(() => {
      nav.popToRoot();
      loadAndMount(id);
    });
    screenEl.appendChild(errorScreen.el);
    return { destroy: () => errorScreen.destroy() };
  });
}
```

with:

```javascript
async function showLoadError(id) {
  const { createLoadError } = await import("./src/ui/screens/load-error.js");
  nav.push("error", (screenEl) => {
    const errorScreen = createLoadError(() => {
      nav.popToRoot();
      loadAndMount(id);
    });
    screenEl.appendChild(errorScreen.el);
    return { destroy: () => errorScreen.destroy() };
  });
}
```

- [ ] **Step 3: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: All pass

- [ ] **Step 4: Commit**

```
git add webapp/app.js
git commit -m "perf(webapp): code-split load-error screen via dynamic import"
```

---

### Task 5: Navbar save button disabled until dirty

**Files:**
- Modify: `webapp/src/ui/screens/edit.js`
- Modify: `webapp/src/mount-form.js`
- Modify: `webapp/css/ios.css`

- [ ] **Step 1: Add disabled style for navbar button**

In `webapp/css/ios.css`, after the existing `.ios-navbar__btn:active` rule (around line 628), add:

```css
.ios-navbar__btn:disabled {
  opacity: 0.3;
  pointer-events: none;
}
```

- [ ] **Step 2: Make save button start disabled in edit.js**

In `webapp/src/ui/screens/edit.js`, find the save button creation (~line 41-45):

```javascript
const saveBtn = document.createElement("button");
saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
saveBtn.type = "button";
saveBtn.textContent = t("Сохранить", "Saqlash");
saveBtn.addEventListener("click", () => onSave?.(), { signal: controller.signal });
```

Add `disabled` attribute:

```javascript
const saveBtn = document.createElement("button");
saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
saveBtn.type = "button";
saveBtn.textContent = t("Сохранить", "Saqlash");
saveBtn.disabled = true;
saveBtn.addEventListener("click", () => onSave?.(), { signal: controller.signal });
```

- [ ] **Step 3: Expose saveBtn in the return object**

In `webapp/src/ui/screens/edit.js`, add `saveBtn` to the return object (~line 256):

```javascript
return {
  el: wrapper,
  validate,
  isDirty,
  getFormData,
  setDisabled,
  phoneManager,
  rerenderPhones,
  saveBtn,
  destroy() {
```

- [ ] **Step 4: Wire checkDirty to toggle saveBtn in mount-form.js**

In `webapp/src/mount-form.js`, update the `checkDirty` function (~line 80):

```javascript
function checkDirty() {
  if (!tg) return;
  if (screen.isDirty()) tg.MainButton.show();
  else tg.MainButton.hide();
}
```

Replace with:

```javascript
function checkDirty() {
  const dirty = screen.isDirty();
  screen.saveBtn.disabled = !dirty;
  if (!tg) return;
  if (dirty) tg.MainButton.show();
  else tg.MainButton.hide();
}
```

- [ ] **Step 5: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: All pass

- [ ] **Step 6: Commit**

```
git add webapp/src/ui/screens/edit.js webapp/src/mount-form.js webapp/css/ios.css
git commit -m "feat(webapp): navbar save button disabled until form is dirty"
```

---

### Task 6: Update rules and run lint

**Files:**
- Modify: `.claude/rules/webapp.md` (project structure — note code splitting pattern)

- [ ] **Step 1: Run Biome lint + format**

Run: `~/.local/bin/biome check --write webapp/`
Expected: No errors

- [ ] **Step 2: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: All pass

- [ ] **Step 3: Final commit**

```
git add -A
git commit -m "chore(webapp): W12 complete — lint clean, all tests pass"
```
