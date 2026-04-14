// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";

// Mock fetch before imports
globalThis.fetch = mock.fn(async () => ({
  ok: true,
  status: 200,
  json: async () => ({}),
}));
globalThis.Telegram = { WebApp: { initData: "x" } };

const { getForm, updateForm, createContact } = await import("../src/api/form.js");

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

describe("createContact", () => {
  beforeEach(() => globalThis.fetch.mock.resetCalls());

  it("calls POST /contact with body", async () => {
    globalThis.fetch.mock.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ contact_id: 99 }),
    }));

    const payload = {
      name: "Test",
      phones: [
        {
          phone: "901234567",
          country_code: "UZ",
          is_primary: true,
          has_telegram: false,
          telegram_username: null,
          has_whatsapp: false,
        },
      ],
    };
    const result = await createContact(payload);

    const [url, opts] = globalThis.fetch.mock.calls[0].arguments;
    assert.match(url, /\/contact$/);
    assert.equal(opts.method, "POST");
    assert.equal(JSON.parse(opts.body).name, "Test");
    assert.equal(result.contact_id, 99);
  });
});
