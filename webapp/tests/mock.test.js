// webapp/tests/mock.test.js
// @ts-check

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { MOCK_CONTACT } from "../src/mock.js";

describe("MOCK_CONTACT", () => {
  it("has all 8 fields", () => {
    const fields = [
      "name",
      "city",
      "age",
      "height",
      "weight",
      "children_count",
      "cesarean_count",
      "blood_type",
    ];
    for (const field of fields) {
      assert.ok(field in MOCK_CONTACT, `missing field: ${field}`);
    }
  });

  it("has phones array with at least one phone", () => {
    assert.ok(Array.isArray(MOCK_CONTACT.phones));
    assert.ok(MOCK_CONTACT.phones.length >= 1);
  });

  it("has exactly one primary phone", () => {
    const primaries = MOCK_CONTACT.phones.filter((p) => p.is_primary);
    assert.equal(primaries.length, 1);
  });

  it("each phone has required fields", () => {
    const required = [
      "id",
      "phone",
      "country_code",
      "is_primary",
      "has_telegram",
      "telegram_username",
      "has_whatsapp",
    ];
    for (const phone of MOCK_CONTACT.phones) {
      for (const field of required) {
        assert.ok(field in phone, `phone missing field: ${field}`);
      }
    }
  });
});
