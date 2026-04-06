# W11: Frontend Error Reporter

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Send frontend JS errors (uncaught exceptions, unhandled rejections) to the backend POST /api/webapp/error endpoint (Phase 76a) so they appear in the Telegram error topic.

**Architecture:** Single `reportError()` function in `webapp/src/api/error.js` that POSTs to `/api/webapp/error` via `apiCall`. Connected to existing `window.onerror` + `unhandledrejection` listeners in `app.js`. 5-second deduplication prevents spam. Fire-and-forget (`.catch(() => {})` — no UI on failure).

**Tech Stack:** Vanilla JS (ESM), existing `apiCall` from `client.js`

---

## File Structure

| Action | File | Responsibility |
|--------|------|---------------|
| Create | `webapp/src/api/error.js` | `reportError(message, stack)` — POST to endpoint, dedup |
| Modify | `webapp/app.js` | Connect `reportError` to error listeners |
| Create | `webapp/tests/error-reporter.test.js` | Unit tests for dedup, payload, fire-and-forget |
| Modify | `.claude/rules/webapp.md` | Add error.js to project structure |

---

### Task 1: Create reportError function + tests

**Files:**
- Create: `webapp/src/api/error.js`
- Create: `webapp/tests/error-reporter.test.js`

- [ ] **Step 1: Write failing tests**

Create `webapp/tests/error-reporter.test.js`:

```javascript
// @ts-check
import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it, mock } from "node:test";

// Mock fetch + Telegram before import
const fetchMock = mock.fn(async () => ({
  ok: true,
  status: 200,
  json: async () => ({ ok: true }),
}));
globalThis.fetch = fetchMock;
globalThis.Telegram = { WebApp: { initData: "test-init-data" } };

// Mock location for contact_id
globalThis.location = /** @type {any} */ ({ search: "?contact_id=42" });

const { reportError, _resetForTest } = await import("../src/api/error.js");

describe("reportError", () => {
  beforeEach(() => {
    fetchMock.mock.resetCalls();
    _resetForTest();
  });

  afterEach(() => {
    fetchMock.mock.restore();
  });

  it("sends POST with correct payload", async () => {
    reportError("TypeError: x is null", "at app.js:15:3");

    // Wait for fire-and-forget fetch to complete
    await new Promise((r) => setTimeout(r, 0));

    assert.equal(fetchMock.mock.callCount(), 1);
    const [url, opts] = fetchMock.mock.calls[0].arguments;
    assert.match(url, /\/error$/);
    assert.equal(opts.method, "POST");

    const body = JSON.parse(opts.body);
    assert.equal(body.message, "TypeError: x is null");
    assert.equal(body.stack, "at app.js:15:3");
    assert.equal(body.contact_id, 42);
  });

  it("sends null stack when not provided", async () => {
    reportError("Some error");

    await new Promise((r) => setTimeout(r, 0));

    const body = JSON.parse(fetchMock.mock.calls[0].arguments[1].body);
    assert.equal(body.stack, null);
  });

  it("deduplicates same message within 5 seconds", async () => {
    reportError("TypeError: x is null");
    reportError("TypeError: x is null");
    reportError("TypeError: x is null");

    await new Promise((r) => setTimeout(r, 0));

    assert.equal(fetchMock.mock.callCount(), 1);
  });

  it("allows different messages", async () => {
    reportError("Error A");
    reportError("Error B");

    await new Promise((r) => setTimeout(r, 0));

    assert.equal(fetchMock.mock.callCount(), 2);
  });

  it("does not throw on fetch failure", async () => {
    fetchMock.mock.mockImplementation(async () => {
      throw new Error("Network down");
    });

    // Should not throw
    reportError("Some error");
    await new Promise((r) => setTimeout(r, 0));
  });

  it("includes current URL in payload", async () => {
    reportError("err", "stack");

    await new Promise((r) => setTimeout(r, 0));

    const body = JSON.parse(fetchMock.mock.calls[0].arguments[1].body);
    assert.equal(typeof body.url, "string");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test webapp/tests/error-reporter.test.js`
Expected: FAIL — `Cannot find module '../src/api/error.js'`

- [ ] **Step 3: Implement reportError**

Create `webapp/src/api/error.js`:

```javascript
// @ts-check
import { apiCall } from "./client.js";

/** @type {string | null} */
let _lastMessage = null;

/** @type {number} */
let _lastTime = 0;

const _DEDUP_MS = 5_000;

/** @type {number} */
const _contactId =
  Number(new URLSearchParams(globalThis.location?.search ?? "").get("contact_id")) || 0;

/**
 * Report a frontend error to the backend. Fire-and-forget.
 * Deduplicates: skips if same message within 5 seconds.
 * @param {string} message
 * @param {string | null} [stack]
 */
export function reportError(message, stack = null) {
  const now = Date.now();
  if (message === _lastMessage && now - _lastTime < _DEDUP_MS) return;

  _lastMessage = message;
  _lastTime = now;

  void apiCall("/error", {
    method: "POST",
    body: JSON.stringify({
      message: message.slice(0, 2000),
      stack: stack ? stack.slice(0, 10000) : null,
      url: globalThis.location?.href ?? null,
      contact_id: _contactId || null,
    }),
  }).catch(() => {});
}

/** Reset dedup state — test only. */
export function _resetForTest() {
  _lastMessage = null;
  _lastTime = 0;
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test webapp/tests/error-reporter.test.js`
Expected: 6 tests PASSED

- [ ] **Step 5: Lint**

Run: `~/.local/bin/biome check --write webapp/src/api/error.js webapp/tests/error-reporter.test.js`

- [ ] **Step 6: Commit**

```bash
git add webapp/src/api/error.js webapp/tests/error-reporter.test.js
git commit -m "feat(webapp): reportError function with 5s dedup"
```

---

### Task 2: Connect reportError to global error listeners

**Files:**
- Modify: `webapp/app.js`

- [ ] **Step 1: Modify app.js error listeners**

Replace the existing error listeners (lines 15-19 of `webapp/app.js`):

Old:
```javascript
// 0. Global error logging
window.addEventListener("error", (e) => {
  console.error("[webapp] Uncaught error:", e.error ?? e.message);
});
window.addEventListener("unhandledrejection", (e) => {
  console.error("[webapp] Unhandled rejection:", e.reason);
});
```

New:
```javascript
import { reportError } from "./src/api/error.js";

// 0. Global error reporting
window.addEventListener("error", (e) => {
  const err = e.error;
  const message = err?.message ?? e.message ?? "Unknown error";
  const stack = err?.stack ?? null;
  console.error("[webapp] Uncaught error:", message);
  reportError(message, stack);
});
window.addEventListener("unhandledrejection", (e) => {
  const reason = e.reason;
  const message = reason?.message ?? String(reason);
  const stack = reason?.stack ?? null;
  console.error("[webapp] Unhandled rejection:", message);
  reportError(message, stack);
});
```

Note: the `import { reportError }` goes at the top of `app.js` with the other imports (line 1-11 area).

- [ ] **Step 2: Lint**

Run: `~/.local/bin/biome check --write webapp/app.js`

- [ ] **Step 3: Run all webapp tests**

Run: `node --test webapp/tests/*.test.js`
Expected: all tests pass

- [ ] **Step 4: Commit**

```bash
git add webapp/app.js
git commit -m "feat(webapp): connect reportError to global error listeners"
```

---

### Task 3: Update rules

**Files:**
- Modify: `.claude/rules/webapp.md`

- [ ] **Step 1: Update webapp.md project structure**

In the `webapp/src/api/` section, add after `form.js` line:

```
│   │   └── error.js             # reportError(message, stack) — fire-and-forget POST to /api/webapp/error, 5s dedup
```

In the `webapp/tests/` section, add:

```
    ├── error-reporter.test.js   # reportError: dedup, payload, fire-and-forget
```

- [ ] **Step 2: Commit**

```bash
git add .claude/rules/webapp.md
git commit -m "docs: add error.js to webapp project structure"
```
