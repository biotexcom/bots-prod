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
globalThis.location = /** @type {any} */ ({
  search: "?contact_id=42",
  href: "https://example.com/?contact_id=42",
});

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
