// webapp/tests/i18n.test.js
// @ts-check

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  BLOOD_TYPES,
  CITIES_RU,
  CITIES_UZ,
  COUNTRY_CODES,
  ERRORS,
  LABELS,
  SAVE_REFUSALS,
  TEXTS,
  t,
} from "../src/i18n.js";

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

  it("SAVE_REFUSALS covers every 409 code bilingually", () => {
    for (const code of ["two_cards", "taken", "call_in_progress", "in_program"]) {
      assert.ok(code in SAVE_REFUSALS, `missing SAVE_REFUSALS.${code}`);
      assert.ok(SAVE_REFUSALS[code].ru.length > 0, `empty ru for ${code}`);
      assert.ok(SAVE_REFUSALS[code].uz.length > 0, `empty uz for ${code}`);
    }
  });

  it("COUNTRY_CODES has a bilingual GE row dialing +995", () => {
    const ge = COUNTRY_CODES.find((c) => c.code === "GE");
    assert.ok(ge, "missing COUNTRY_CODES row for GE");
    assert.equal(ge.dial, "+995");
    assert.ok(ge.name.ru.length > 0, "missing ru name for GE");
    assert.ok(ge.name.uz.length > 0, "missing uz name for GE");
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
      "name_required",
      "phone_required_create",
    ];
    for (const key of keys) {
      assert.ok(key in ERRORS, `missing error: ${key}`);
      assert.ok(ERRORS[key].ru, `missing ru error for: ${key}`);
      assert.ok(ERRORS[key].uz, `missing uz error for: ${key}`);
    }
  });
});

describe("TEXTS — W3 screen texts", () => {
  it("has all required keys", () => {
    const keys = ["main_button", "load_error", "retry", "save_error", "success", "create_button"];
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
