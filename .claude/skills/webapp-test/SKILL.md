---
name: webapp-test
description: Write and run unit tests for webapp JS functions using node:test (built-in, no npm).
disable-model-invocation: true
---
Write unit tests for pure JS functions in webapp/, run them, fix failures.

## Steps
1. Read all `.js` files in `webapp/src/`
2. Identify pure functions (no DOM dependency): validation, state store, utils, API client helpers
3. Write tests in `webapp/tests/` using `node:test` + `node:assert` (built-in Node.js 20+, no npm)
4. Run: `node --test webapp/tests/`
5. If tests fail — fix the code or tests
6. Show summary: tests passed/failed

## Test file format
```javascript
import { describe, it } from "node:test";
import assert from "node:assert/strict";

describe("function name", () => {
  it("does something", () => {
    assert.strictEqual(actual, expected);
  });
});
```

## What to test
- Validation functions (age range, required fields, phone format)
- State store (subscribe, notify, state changes)
- Config (dev/prod URL detection)
- API client helpers (error parsing, header construction)
- Utility functions (formatting, parsing)

## What NOT to test
- DOM manipulation (needs browser, too brittle without framework)
- Telegram SDK calls (needs real WebView)
- CSS (visual, not testable with node)
