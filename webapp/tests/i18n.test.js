// webapp/tests/i18n.test.js
// @ts-check

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { BLOOD_TYPES, CITIES_RU, CITIES_UZ, ERRORS, LABELS, PLACEHOLDERS, t } from "../src/i18n.js";

describe("i18n", () => {
  it("t() returns ru by default", () => {
    assert.equal(t("Имя", "Ism"), "Имя");
  });

  it("LABELS has all 8 field keys", () => {
    const keys = [
      "name",
      "city",
      "age",
      "height",
      "weight",
      "children_count",
      "cesarean_count",
      "blood_type",
    ];
    for (const key of keys) {
      assert.ok(key in LABELS, `missing label: ${key}`);
      assert.ok(LABELS[key].ru, `missing ru label for: ${key}`);
      assert.ok(LABELS[key].uz, `missing uz label for: ${key}`);
    }
  });

  it("CITIES_RU has 14 entries", () => {
    assert.equal(CITIES_RU.length, 14);
  });

  it("CITIES_UZ has 14 entries", () => {
    assert.equal(CITIES_UZ.length, 14);
  });

  it("BLOOD_TYPES has 9 entries", () => {
    assert.equal(BLOOD_TYPES.length, 9);
  });

  it("PLACEHOLDERS has entries for text fields", () => {
    for (const key of ["name", "age", "height", "weight"]) {
      assert.ok(key in PLACEHOLDERS, `missing placeholder: ${key}`);
    }
  });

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
    ];
    for (const key of keys) {
      assert.ok(key in ERRORS, `missing error: ${key}`);
      assert.ok(ERRORS[key].ru, `missing ru error for: ${key}`);
      assert.ok(ERRORS[key].uz, `missing uz error for: ${key}`);
    }
  });
});
