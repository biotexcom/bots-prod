# W3: Telegram SDK + API Client — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Connect the edit form to real API with Telegram SDK integration (MainButton, BackButton), loading skeleton, error/success states.

**Architecture:** Single-screen app — no router, no reactive store. `app.js` orchestrates: parse contact_id → show skeleton → fetch API → mount form + wire SDK buttons. API layer separated into `src/api/` (client + form). Procedural state flow — loading/error/ready/saving/success.

**Tech Stack:** Vanilla JS ESM, Telegram WebApp SDK, fetch API, node:test

---

## File Map

| Action | File | Responsibility |
|--------|------|---------------|
| Create | `src/api/client.js` | `apiCall()` — fetch wrapper with `tma` auth, timeout, error handling |
| Create | `src/api/form.js` | `getForm(id)`, `updateForm(id, data)` — typed API calls |
| Create | `src/ui/screens/load-error.js` | Centered ⚠️ + error message + retry button component |
| Create | `src/ui/screens/success-overlay.js` | Green ✓ overlay → auto-close after 0.5s |
| Create | `css/states.css` | Load-error + success-overlay styles |
| Create | `tests/api-client.test.js` | apiCall auth, errors, timeout |
| Create | `tests/api-form.test.js` | getForm/updateForm URL + method |
| Create | `tests/load-error.test.js` | Structure + retry callback |
| Create | `tests/success-overlay.test.js` | Structure + timer |
| Modify | `src/i18n.js` | Add `TEXTS` — MainButton, load error, save error, success |
| Modify | `app.js` | Full rewrite — API fetch, state flow, SDK wiring |
| Modify | `index.html` | Add `states.css` link |
| Modify | `tests/i18n.test.js` | Cover new TEXTS keys |

## Key Decisions

1. **No reactive store** — single-screen app, procedural orchestration in app.js
2. **contact_id from URL query params** — `WebAppInfo(url=...?contact_id=N)` inline button sets URL
3. **Dev fallback** — no contact_id + IS_DEV → use MOCK_CONTACT, skip API
4. **Phone passthrough** — W3 doesn't edit phones; original phones from GET sent back in PUT (stripped of `id`)
5. **Named handler functions** — MainButton.onClick/offClick requires same reference for cleanup
6. **10s fetch timeout** — AbortController in apiCall, covers slow networks
7. **401 → close app** — expired session, no recovery possible

---

### Task 1: API Client Layer

**Files:**
- Create: `webapp/src/api/client.js`
- Create: `webapp/src/api/form.js`
- Create: `webapp/tests/api-client.test.js`
- Create: `webapp/tests/api-form.test.js`

**Context files to read:**
- `webapp/src/config.js` — `API_URL`, `IS_DEV`
- `call_bot/api/routes/webapp/schemas.py` — response/request shapes
- `call_bot/api/routes/webapp/auth.py` — `Authorization: tma <initData>` header format

- [ ] **Step 1: Write api client tests**

Create `webapp/tests/api-client.test.js`:

```js
// @ts-check
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it, mock } from "node:test";

// Mock globals before import
const fetchMock = mock.fn();
globalThis.fetch = fetchMock;
globalThis.Telegram = { WebApp: { initData: "test-init-data" } };

const { apiCall, ApiError } = await import("../src/api/client.js");

describe("apiCall", () => {
  beforeEach(() => fetchMock.mock.resetCalls());

  afterEach(() => {
    fetchMock.mock.mockImplementation(undefined);
  });

  it("adds Authorization header with initData", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ data: 1 }),
    }));

    await apiCall("/form/1");

    const [url, opts] = fetchMock.mock.calls[0].arguments;
    assert.match(url, /\/form\/1$/);
    assert.equal(opts.headers.Authorization, "tma test-init-data");
    assert.equal(opts.headers["Content-Type"], "application/json");
  });

  it("returns parsed JSON on success", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ name: "Test" }),
    }));

    const result = await apiCall("/form/1");
    assert.deepEqual(result, { name: "Test" });
  });

  it("throws ApiError with detail on 4xx", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: false,
      status: 404,
      json: async () => ({ detail: "contact_not_found" }),
    }));

    await assert.rejects(() => apiCall("/form/999"), (err) => {
      assert.ok(err instanceof ApiError);
      assert.equal(err.status, 404);
      assert.equal(err.detail, "contact_not_found");
      return true;
    });
  });

  it("throws ApiError with fallback message on 5xx without body", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: false,
      status: 500,
      json: async () => { throw new Error("no json"); },
    }));

    await assert.rejects(() => apiCall("/form/1"), (err) => {
      assert.ok(err instanceof ApiError);
      assert.equal(err.status, 500);
      assert.equal(err.detail, "HTTP 500");
      return true;
    });
  });

  it("sends PUT with JSON body", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    }));

    await apiCall("/form/1", {
      method: "PUT",
      body: JSON.stringify({ name: "Test" }),
    });

    const [, opts] = fetchMock.mock.calls[0].arguments;
    assert.equal(opts.method, "PUT");
    assert.equal(opts.body, '{"name":"Test"}');
  });
});

describe("ApiError", () => {
  it("has status and detail properties", () => {
    const err = new ApiError(422, "validation_error");
    assert.equal(err.status, 422);
    assert.equal(err.detail, "validation_error");
    assert.equal(err.name, "ApiError");
    assert.ok(err instanceof Error);
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test webapp/tests/api-client.test.js`
Expected: FAIL — `src/api/client.js` does not exist

- [ ] **Step 3: Implement API client**

Create `webapp/src/api/client.js`:

```js
// @ts-check
import { API_URL } from "../config.js";

const tg = globalThis.Telegram?.WebApp;

/** API error with HTTP status and detail message. */
export class ApiError extends Error {
  /**
   * @param {number} status
   * @param {string} detail
   */
  constructor(status, detail) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

/**
 * Authenticated API call with timeout.
 * @param {string} path — e.g. "/form/123"
 * @param {RequestInit} [options]
 * @returns {Promise<unknown>}
 */
export async function apiCall(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10_000);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(tg?.initData ? { Authorization: `tma ${tg.initData}` } : {}),
        .../** @type {Record<string, string>} */ (options.headers ?? {}),
      },
    });

    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new ApiError(res.status, body.detail ?? `HTTP ${res.status}`);
    }

    return res.json();
  } finally {
    clearTimeout(timeout);
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test webapp/tests/api-client.test.js`
Expected: 6 tests PASS

- [ ] **Step 5: Write form API tests**

Create `webapp/tests/api-form.test.js`:

```js
// @ts-check
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it, mock } from "node:test";

// Mock fetch before imports
globalThis.fetch = mock.fn(async () => ({
  ok: true,
  status: 200,
  json: async () => ({}),
}));
globalThis.Telegram = { WebApp: { initData: "x" } };

const { getForm, updateForm } = await import("../src/api/form.js");

describe("getForm", () => {
  beforeEach(() => globalThis.fetch.mock.resetCalls());

  it("calls GET /form/{id}", async () => {
    globalThis.fetch.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ name: "Test", phones: [] }),
    }));

    const data = await getForm(42);

    const [url, opts] = globalThis.fetch.mock.calls[0].arguments;
    assert.match(url, /\/form\/42$/);
    assert.equal(opts.method, undefined); // GET is default
    assert.equal(data.name, "Test");
  });
});

describe("updateForm", () => {
  beforeEach(() => globalThis.fetch.mock.resetCalls());

  it("calls PUT /form/{id} with body", async () => {
    globalThis.fetch.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    }));

    const payload = { name: "Updated", phones: [] };
    const result = await updateForm(42, payload);

    const [url, opts] = globalThis.fetch.mock.calls[0].arguments;
    assert.match(url, /\/form\/42$/);
    assert.equal(opts.method, "PUT");
    assert.equal(JSON.parse(opts.body).name, "Updated");
    assert.equal(result.ok, true);
  });
});
```

- [ ] **Step 6: Implement form API**

Create `webapp/src/api/form.js`:

```js
// @ts-check
import { apiCall } from "./client.js";

/**
 * @typedef {import("../ui/components/phone-list.js").PhoneData} PhoneData
 */

/**
 * Form data returned by GET /form/{id}.
 * @typedef {{
 *   name: string | null,
 *   city: string | null,
 *   age: number | null,
 *   height: number | null,
 *   weight: number | null,
 *   children_count: number | null,
 *   cesarean_count: number | null,
 *   blood_type: string | null,
 *   phones: PhoneData[]
 * }} FormDataResponse
 */

/**
 * Fetch contact form data.
 * @param {number} contactId
 * @returns {Promise<FormDataResponse>}
 */
export function getForm(contactId) {
  return /** @type {Promise<FormDataResponse>} */ (apiCall(`/form/${contactId}`));
}

/**
 * Save contact form data.
 * @param {number} contactId
 * @param {Record<string, unknown>} data
 * @returns {Promise<{ok: boolean}>}
 */
export function updateForm(contactId, data) {
  return /** @type {Promise<{ok: boolean}>} */ (
    apiCall(`/form/${contactId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    })
  );
}
```

- [ ] **Step 7: Run all API tests**

Run: `node --test webapp/tests/api-client.test.js webapp/tests/api-form.test.js`
Expected: all PASS

- [ ] **Step 8: Commit**

```
feat(webapp): add API client with initData auth and form endpoints (W3)
```

---

### Task 2: i18n + UI Components (Load Error, Success Overlay)

**Files:**
- Modify: `webapp/src/i18n.js`
- Create: `webapp/src/ui/screens/load-error.js`
- Create: `webapp/src/ui/screens/success-overlay.js`
- Create: `webapp/css/states.css`
- Modify: `webapp/index.html`
- Create: `webapp/tests/load-error.test.js`
- Create: `webapp/tests/success-overlay.test.js`
- Modify: `webapp/tests/i18n.test.js`

**Context files to read:**
- `docs/webapp/edit-form.md` — loading/error/success state specs
- `webapp/src/i18n.js` — existing i18n structure
- `webapp/src/utils/dom.js` — `el()` helper
- `webapp/css/base.css` — CSS variables
- `webapp/src/ui/components/skeleton.js` — existing component pattern reference
- `webapp/src/ui/components/toast.js` — existing component pattern reference

- [ ] **Step 1: Add i18n strings**

Add to end of `webapp/src/i18n.js`, before the closing (after `COUNTRY_CODES`):

```js
/** Screen-level texts (W3). */
export const TEXTS = {
  main_button: { ru: "Обновить", uz: "Yangilash" },
  load_error: {
    ru: "Не удалось загрузить, попробуйте ещё раз",
    uz: "Yuklab bo'lmadi, qayta urinib ko'ring",
  },
  retry: { ru: "Повторить", uz: "Qayta urinish" },
  save_error: {
    ru: "Не удалось сохранить, попробуйте ещё раз",
    uz: "Saqlab bo'lmadi, qayta urinib ko'ring",
  },
  success: { ru: "Сохранено", uz: "Saqlandi" },
};
```

- [ ] **Step 2: Write load-error tests**

Create `webapp/tests/load-error.test.js`:

```js
// @ts-check
import assert from "node:assert/strict";
import { describe, it, mock } from "node:test";

// Minimal DOM shim for node:test
globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    const el = {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      dataset: {},
      style: {},
      setAttribute() {},
      appendChild(child) { this.children.push(child); },
      append(...items) { this.children.push(...items); },
      remove() {},
      addEventListener: mock.fn(),
    };
    return el;
  },
});

globalThis.Telegram = undefined;

const { createLoadError } = await import("../src/ui/screens/load-error.js");

describe("createLoadError", () => {
  it("creates element with error icon, message, and retry button", () => {
    const onRetry = mock.fn();
    const screen = createLoadError(onRetry);

    assert.ok(screen.el);
    assert.equal(screen.el.className, "load-error");
    // 3 children: icon, message, button
    assert.equal(screen.el.children.length, 3);
    assert.equal(screen.el.children[0].className, "load-error-icon");
    assert.equal(screen.el.children[1].className, "load-error-message");
    assert.equal(screen.el.children[2].className, "load-error-retry");
  });

  it("retry button has click listener", () => {
    const onRetry = mock.fn();
    const screen = createLoadError(onRetry);
    const btn = screen.el.children[2];

    assert.equal(btn.addEventListener.mock.callCount(), 1);
    const [event] = btn.addEventListener.mock.calls[0].arguments;
    assert.equal(event, "click");
  });

  it("has destroy method", () => {
    const screen = createLoadError(() => {});
    assert.equal(typeof screen.destroy, "function");
  });
});
```

- [ ] **Step 3: Implement load-error component**

Create `webapp/src/ui/screens/load-error.js`:

```js
// @ts-check
import { getLang, TEXTS } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * Create load error screen with retry button.
 * @param {() => void} onRetry
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createLoadError(onRetry) {
  const lang = getLang();
  const container = el("div", "load-error");

  const icon = el("div", "load-error-icon", "⚠️");
  const message = el("div", "load-error-message", TEXTS.load_error[lang]);
  const retry = el("button", "load-error-retry", TEXTS.retry[lang]);
  retry.addEventListener("click", onRetry, { once: true });

  container.append(icon, message, retry);

  return {
    el: container,
    destroy() {
      container.remove();
    },
  };
}
```

- [ ] **Step 4: Run load-error tests**

Run: `node --test webapp/tests/load-error.test.js`
Expected: 3 tests PASS

- [ ] **Step 5: Write success-overlay tests**

Create `webapp/tests/success-overlay.test.js`:

```js
// @ts-check
import assert from "node:assert/strict";
import { describe, it, mock } from "node:test";

globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    return {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      style: {},
      appendChild(child) { this.children.push(child); },
      append(...items) { this.children.push(...items); },
      remove() {},
    };
  },
});

globalThis.Telegram = undefined;

const { createSuccessOverlay } = await import("../src/ui/screens/success-overlay.js");

describe("createSuccessOverlay", () => {
  it("creates element with check icon and success text", () => {
    const overlay = createSuccessOverlay(() => {});

    assert.ok(overlay.el);
    assert.equal(overlay.el.className, "success-overlay");
    assert.equal(overlay.el.children.length, 2);
    assert.equal(overlay.el.children[0].className, "success-check");
    assert.equal(overlay.el.children[0].textContent, "✓");
    assert.equal(overlay.el.children[1].className, "success-text");
  });

  it("calls onDone after 500ms", async () => {
    const onDone = mock.fn();
    createSuccessOverlay(onDone);

    assert.equal(onDone.mock.callCount(), 0);
    await new Promise((r) => setTimeout(r, 600));
    assert.equal(onDone.mock.callCount(), 1);
  });

  it("destroy clears timer", async () => {
    const onDone = mock.fn();
    const overlay = createSuccessOverlay(onDone);
    overlay.destroy();

    await new Promise((r) => setTimeout(r, 600));
    assert.equal(onDone.mock.callCount(), 0);
  });
});
```

- [ ] **Step 6: Implement success-overlay component**

Create `webapp/src/ui/screens/success-overlay.js`:

```js
// @ts-check
import { getLang, TEXTS } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * Create success overlay — green ✓ + text, auto-closes after 0.5s.
 * @param {() => void} onDone — called after 500ms delay
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSuccessOverlay(onDone) {
  const container = el("div", "success-overlay");

  const check = el("div", "success-check", "✓");
  const text = el("div", "success-text", TEXTS.success[getLang()]);
  container.append(check, text);

  const timer = setTimeout(onDone, 500);

  return {
    el: container,
    destroy() {
      clearTimeout(timer);
      container.remove();
    },
  };
}
```

- [ ] **Step 7: Run success-overlay tests**

Run: `node --test webapp/tests/success-overlay.test.js`
Expected: 3 tests PASS

- [ ] **Step 8: Create CSS for states**

Create `webapp/css/states.css`:

```css
/* webapp/css/states.css — load-error + success-overlay */

/* --- Load error screen --- */
.load-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-xl);
  min-height: 60vh;
  text-align: center;
}

.load-error-icon {
  font-size: 48px;
  margin-bottom: var(--space-md);
}

.load-error-message {
  font-size: 15px;
  color: var(--hint);
  line-height: 1.4;
  margin-bottom: var(--space-lg);
}

.load-error-retry {
  font-size: 16px;
  color: var(--btn-text);
  background: var(--btn-bg);
  padding: 12px 24px;
  border-radius: var(--radius-input);
  min-height: 44px;
}

.load-error-retry:active {
  opacity: 0.65;
}

/* --- Success overlay --- */
.success-overlay {
  position: fixed;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: var(--bg);
  z-index: 300;
  animation: fade-in 0.2s ease;
}

.success-check {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: #34c759;
  color: #fff;
  font-size: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: var(--space-md);
}

.success-text {
  font-size: 17px;
  color: var(--text);
  font-weight: 600;
}

@keyframes fade-in {
  from { opacity: 0; }
  to { opacity: 1; }
}
```

- [ ] **Step 9: Add states.css to index.html**

In `webapp/index.html`, add after the skeleton.css link:

```html
  <link rel="stylesheet" href="css/states.css">
```

- [ ] **Step 10: Add i18n TEXTS coverage to existing tests**

Add to `webapp/tests/i18n.test.js` (append new describe block):

```js
describe("TEXTS — W3 screen texts", () => {
  const { TEXTS } = await import("../src/i18n.js");

  it("has all required keys", () => {
    const keys = ["main_button", "load_error", "retry", "save_error", "success"];
    for (const key of keys) {
      assert.ok(key in TEXTS, `missing TEXTS.${key}`);
      assert.ok("ru" in TEXTS[key], `missing TEXTS.${key}.ru`);
      assert.ok("uz" in TEXTS[key], `missing TEXTS.${key}.uz`);
    }
  });

  it("all values are non-empty strings", () => {
    for (const [key, langs] of Object.entries(TEXTS)) {
      assert.ok(langs.ru.length > 0, `empty TEXTS.${key}.ru`);
      assert.ok(langs.uz.length > 0, `empty TEXTS.${key}.uz`);
    }
  });
});
```

- [ ] **Step 11: Run all component tests**

Run: `node --test webapp/tests/load-error.test.js webapp/tests/success-overlay.test.js webapp/tests/i18n.test.js`
Expected: all PASS

- [ ] **Step 12: Commit**

```
feat(webapp): add load-error, success-overlay components and i18n texts (W3)
```

---

### Task 3: App Orchestrator — Rewrite `app.js`

**Files:**
- Modify: `webapp/app.js` (full rewrite)

**Context files to read:**
- `webapp/src/api/client.js` — `apiCall`, `ApiError` (from Task 1)
- `webapp/src/api/form.js` — `getForm`, `updateForm`, `FormDataResponse` typedef (from Task 1)
- `webapp/src/ui/screens/edit.js` — `createEditScreen` return type: `{ el, validate, isDirty, getFormData, setDisabled, destroy }`
- `webapp/src/ui/components/skeleton.js` — `createSkeleton` return type: `{ el, destroy }`
- `webapp/src/ui/screens/load-error.js` — `createLoadError(onRetry)` (from Task 2)
- `webapp/src/ui/screens/success-overlay.js` — `createSuccessOverlay(onDone)` (from Task 2)
- `webapp/src/ui/components/toast.js` — `createToast(message, opts)` return: `{ el, destroy }`
- `webapp/src/i18n.js` — `initLang`, `t`, `getLang`, `TEXTS` (TEXTS from Task 2)
- `webapp/src/config.js` — `IS_DEV`
- `webapp/src/mock.js` — `MOCK_CONTACT`
- `docs/webapp/edit-form.md` — form states spec, MainButton behavior, save/success/error flows

**Key behaviors:**
1. Parse `contact_id` from `?contact_id=N` URL query param
2. Dev mode (no contact_id + IS_DEV) → use MOCK_CONTACT, skip API
3. No contact_id in prod → `showAlert("Missing contact ID")` → close
4. Loading → show skeleton → `getForm(id)` → mount form
5. Load error (network/5xx) → show load-error screen with retry
6. Load error (401) → `showAlert` → close (session expired)
7. Load error (403/404) → `showAlert(detail)` → close
8. MainButton hidden until `isDirty()` — checked on `input`/`change` events via event delegation
9. MainButton click → `validate()` → if errors: return → else: `save()`
10. Save → `setDisabled(true)` + `MainButton.showProgress(false)` + `BackButton.hide()`
11. Save success → haptic `"success"` → success overlay → 0.5s → `tg.close()`
12. Save error → re-enable form + toast "Не удалось сохранить..." auto-hide 3s
13. BackButton always visible (in ready state) → `tg.close()`
14. Phones from GET passed through unchanged to PUT (strip `id` field for PhoneInput schema)

- [ ] **Step 1: Rewrite app.js**

Replace entire `webapp/app.js` content:

```js
// @ts-check
import { IS_DEV } from "./src/config.js";
import { getLang, initLang, TEXTS } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { ApiError } from "./src/api/client.js";
import { getForm, updateForm } from "./src/api/form.js";
import { createEditScreen } from "./src/ui/screens/edit.js";
import { createSkeleton } from "./src/ui/components/skeleton.js";
import { createLoadError } from "./src/ui/screens/load-error.js";
import { createSuccessOverlay } from "./src/ui/screens/success-overlay.js";
import { createToast } from "./src/ui/components/toast.js";

const tg = globalThis.Telegram?.WebApp;

// 1. Telegram lifecycle — immediately, before any async
if (tg) {
  tg.ready();
  tg.expand();
  if (tg.isVersionAtLeast("7.7")) {
    tg.disableVerticalSwipes();
  }
}

initLang();

const app = /** @type {HTMLElement} */ (document.getElementById("app"));

// 2. Parse contact_id from URL query params
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;

// 3. Boot
if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm(MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
}

// --- State management ---

/** @type {(() => void) | null} */
let currentCleanup = null;

/** Remove current screen and cleanup listeners. */
function clear() {
  currentCleanup?.();
  currentCleanup = null;
  app.textContent = "";
}

// --- Loading + error ---

/**
 * Fetch form data from API, then mount form or show error.
 * @param {number} id
 */
async function loadAndMount(id) {
  clear();
  const skeleton = createSkeleton();
  app.appendChild(skeleton.el);

  try {
    const data = await getForm(id);
    skeleton.destroy();
    mountForm(data);
  } catch (err) {
    skeleton.destroy();

    if (err instanceof ApiError && err.status === 401) {
      tg?.showAlert("Session expired");
      tg?.close();
      return;
    }
    if (err instanceof ApiError && (err.status === 403 || err.status === 404)) {
      tg?.showAlert(err.detail);
      tg?.close();
      return;
    }

    clear();
    const errorScreen = createLoadError(() => loadAndMount(id));
    app.appendChild(errorScreen.el);

    // BackButton closes Mini App on error screen
    const onErrorBack = () => tg?.close();
    showBackButton(onErrorBack);

    currentCleanup = () => {
      errorScreen.destroy();
      if (tg) {
        tg.BackButton.offClick(onErrorBack);
        tg.BackButton.hide();
      }
    };
  }
}

// --- Form screen ---

/**
 * Mount the edit form with MainButton + BackButton wiring.
 * @param {import("./src/api/form.js").FormDataResponse} data
 */
function mountForm(data) {
  clear();
  const controller = new AbortController();
  const screen = createEditScreen(data);
  app.appendChild(screen.el);

  // Phones passthrough — strip `id` for PhoneInput schema
  const phonesPayload = data.phones.map((p) => ({
    phone: p.phone,
    country_code: p.country_code,
    is_primary: p.is_primary,
    has_telegram: p.has_telegram,
    telegram_username: p.telegram_username,
    has_whatsapp: p.has_whatsapp,
  }));

  // --- MainButton: hidden until dirty ---
  const lang = getLang();

  function onMainButtonClick() {
    if (!screen.validate()) {
      tg?.HapticFeedback?.notificationOccurred("error");
      return;
    }
    save();
  }

  if (tg) {
    tg.MainButton.setParams({
      text: TEXTS.main_button[lang],
      is_visible: false,
    });
    tg.MainButton.onClick(onMainButtonClick);
  }

  // Dirty tracking via event delegation
  function checkDirty() {
    if (!tg) return;
    if (screen.isDirty()) {
      tg.MainButton.show();
    } else {
      tg.MainButton.hide();
    }
  }

  screen.el.addEventListener("input", checkDirty, { signal: controller.signal });
  screen.el.addEventListener("change", checkDirty, { signal: controller.signal });

  // --- BackButton: close Mini App ---
  const onBack = () => tg?.close();
  showBackButton(onBack);

  // --- Save flow ---
  async function save() {
    screen.setDisabled(true);
    if (tg) {
      tg.MainButton.showProgress(false);
      tg.BackButton.hide();
    }

    const payload = { ...screen.getFormData(), phones: phonesPayload };

    try {
      await updateForm(contactId, payload);
      tg?.HapticFeedback?.notificationOccurred("success");

      const overlay = createSuccessOverlay(() => tg?.close());
      document.body.appendChild(overlay.el);
    } catch {
      screen.setDisabled(false);
      if (tg) {
        tg.MainButton.hideProgress();
        tg.MainButton.show();
        tg.BackButton.show();
      }
      const toast = createToast(TEXTS.save_error[lang]);
      document.body.appendChild(toast.el);
    }
  }

  // --- Cleanup ---
  currentCleanup = () => {
    controller.abort();
    screen.destroy();
    if (tg) {
      tg.MainButton.offClick(onMainButtonClick);
      tg.MainButton.hide();
      tg.BackButton.offClick(onBack);
      tg.BackButton.hide();
    }
  };
}

// --- SDK helpers ---

/**
 * Show BackButton with handler. Cleans up previous handler.
 * @param {() => void} handler
 */
function showBackButton(handler) {
  if (!tg) return;
  tg.BackButton.show();
  tg.BackButton.onClick(handler);
}
```

- [ ] **Step 2: Verify in browser (dev mode)**

Run: `python3 -m http.server 8080 -d webapp`
Open: `http://localhost:8080/` in browser (no contact_id → dev mode → mock data)

Expected:
- Form renders with mock data (same as W2)
- No console errors
- MainButton not visible (no tg SDK in browser)

- [ ] **Step 3: Verify loading state (fake slow API)**

Open: `http://localhost:8080/?contact_id=1` in browser
Expected: skeleton shows briefly → ApiError (no real API in dev browser)
Then: load-error screen with ⚠️ + retry button (since fetch fails outside Telegram)

- [ ] **Step 4: Commit**

```
feat(webapp): rewrite app.js with API fetch, SDK wiring, state flow (W3)
```

---

### Task 4: Rules + Spec Sync

**Files:**
- Modify: `.claude/rules/webapp.md` — update project structure
- Modify: `webapp/tests/i18n.test.js` — verify TEXTS coverage (if not done in Task 2)

- [ ] **Step 1: Update webapp.md project structure**

In `.claude/rules/webapp.md`, replace the project structure block with updated version adding:
- `src/api/client.js` — apiCall with tma auth, timeout, ApiError
- `src/api/form.js` — getForm, updateForm — typed API calls
- `src/ui/screens/load-error.js` — ⚠️ + retry button component
- `src/ui/screens/success-overlay.js` — ✓ overlay → auto-close 0.5s
- `css/states.css` — Load-error + success-overlay styles
- `tests/api-client.test.js` — apiCall auth, errors, timeout
- `tests/api-form.test.js` — getForm/updateForm URL + method
- `tests/load-error.test.js` — component structure + callbacks
- `tests/success-overlay.test.js` — component structure + timer
- Update `app.js` description: Boot: tg lifecycle → parse contact_id → API fetch → mount form, SDK wiring (MainButton, BackButton)
- Update `src/i18n.js` description: add TEXTS

Updated tree:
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
│   ├── api/
│   │   ├── client.js            # apiCall(path, opts) — fetch + Authorization tma header, 10s timeout, ApiError class
│   │   └── form.js              # getForm(id), updateForm(id, data) — typed API calls to /form/{id}
│   ├── ui/
│   │   ├── screens/
│   │   │   ├── edit.js          # Edit form screen (8 fields + phone list + sheet + validation + dirty tracking)
│   │   │   ├── load-error.js    # Load error screen (⚠️ icon + message + retry button)
│   │   │   └── success-overlay.js # Success overlay (green ✓ + "Сохранено" → 0.5s → close)
│   │   └── components/
│   │       ├── field.js         # Text input field (label + input + error slot + showError/clearError)
│   │       ├── select-field.js  # Native <select> wrapper (label + select + chevron)
│   │       ├── phone-list.js    # Phone list section (rows + add button + event delegation)
│   │       ├── phone-sheet.js   # Bottom sheet for phone edit/add (toggles + country select)
│   │       ├── skeleton.js      # Shimmer loading skeleton (2-section layout)
│   │       └── toast.js         # Error toast (auto-hide, inline CSS injection)
│   └── utils/
│       └── dom.js               # el(tag, className, text) helper
├── css/
│   ├── base.css                 # Reset, Telegram theme vars, spacing system, typography
│   ├── form.css                 # iOS-style grouped sections, field rows, select chevron, form-disabled
│   ├── phone.css                # Phone list, bottom sheet, toggles, username field
│   ├── skeleton.css             # Shimmer @keyframes animation
│   └── states.css               # Load-error + success-overlay screen styles
├── assets/                      # Icons, images (future)
└── tests/                       # Unit tests (node:test)
    ├── mock.test.js             # Mock data structure validation
    ├── i18n.test.js             # i18n labels, cities, blood types, errors, TEXTS coverage
    ├── validation.test.js       # Validation rules: name, numeric, validateAll, toTitleCase
    ├── form-state.test.js       # Dirty tracking: isDirty, getChanges
    ├── api-client.test.js       # apiCall: auth header, error handling, timeout
    ├── api-form.test.js         # getForm/updateForm: URL, method, body
    ├── load-error.test.js       # Load-error screen: structure, retry callback
    └── success-overlay.test.js  # Success overlay: structure, timer, destroy
```

- [ ] **Step 2: Run all tests to confirm nothing broke**

Run: `node --test webapp/tests/*.test.js`
Expected: all tests PASS (W1 + W2 + W3 tests)

- [ ] **Step 3: Commit**

```
docs(webapp): update project structure for W3 (API layer, state screens)
```

---

## Dependency Graph

```
Task 1 (API layer) ───┐
                      ├──→ Task 3 (App orchestrator) ──→ Task 4 (Rules sync)
Task 2 (Components)  ─┘
```

Tasks 1 and 2 can run **in parallel**. Task 3 depends on both. Task 4 depends on 3.

## Spec Coverage Check

| Spec requirement (edit-form.md) | Task |
|---|---|
| Loading shimmer skeleton | Task 3 (existing skeleton.js, shown during fetch) |
| Load error: ⚠️ + message + retry | Task 2 (load-error.js) + Task 3 (wiring) |
| Saving: form dimmed + disabled | Task 3 (setDisabled + MainButton.showProgress) |
| Save error: red toast 3s | Task 3 (existing toast.js) |
| Success: green ✓ + 0.5s → close | Task 2 (success-overlay.js) + Task 3 (wiring) |
| MainButton "Обновить"/"Yangilash" | Task 2 (i18n) + Task 3 (wiring) |
| MainButton hidden until dirty | Task 3 (input/change event delegation → isDirty) |
| BackButton closes Mini App | Task 3 (tg.close on click) |
| API auth: `tma ${initData}` | Task 1 (client.js) |
| 401 → session expired → close | Task 3 (loadAndMount catch) |
| 403/404 → alert → close | Task 3 (loadAndMount catch) |
| Dev fallback to mock data | Task 3 (IS_DEV check) |
| Phones passthrough (W4 later) | Task 3 (strip id, send unchanged) |
