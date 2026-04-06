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
    fetchMock.mock.restore();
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

    await assert.rejects(
      () => apiCall("/form/999"),
      (err) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 404);
        assert.equal(err.detail, "contact_not_found");
        return true;
      },
    );
  });

  it("throws ApiError with fallback message on 5xx without body", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: false,
      status: 500,
      json: async () => {
        throw new Error("no json");
      },
    }));

    await assert.rejects(
      () => apiCall("/form/1"),
      (err) => {
        assert.ok(err instanceof ApiError);
        assert.equal(err.status, 500);
        assert.equal(err.detail, "HTTP 500");
        return true;
      },
    );
  });

  it("aborts when caller signal fires", async () => {
    const controller = new AbortController();
    fetchMock.mock.mockImplementation(
      async (/** @type {string} */ _url, /** @type {RequestInit} */ opts) => {
        return new Promise((_, reject) => {
          opts.signal?.addEventListener("abort", () => {
            reject(new DOMException("The operation was aborted.", "AbortError"));
          });
        });
      },
    );

    const promise = apiCall("/form/1", { signal: controller.signal });
    controller.abort();

    await assert.rejects(
      () => promise,
      (err) => {
        assert.equal(err.name, "AbortError");
        return true;
      },
    );
  });

  it("passes AbortSignal to fetch", async () => {
    fetchMock.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({}),
    }));

    await apiCall("/form/1");

    const [, opts] = fetchMock.mock.calls[0].arguments;
    assert.ok(opts.signal instanceof AbortSignal, "signal must be an AbortSignal");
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
