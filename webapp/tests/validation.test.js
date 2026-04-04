// webapp/tests/validation.test.js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { toTitleCase, validateAll, validateField } from "../src/validation.js";

describe("validateField — name", () => {
  it("returns null for empty (not required)", () => {
    assert.equal(validateField("name", ""), null);
  });
  it("returns null for valid Cyrillic name", () => {
    assert.equal(validateField("name", "Мухаббатхон"), null);
  });
  it("returns null for valid Latin name", () => {
    assert.equal(validateField("name", "Muhabbatxon"), null);
  });
  it("returns null for 3-word name", () => {
    assert.equal(validateField("name", "Мухаббатхон Абдурахманова Ботировна"), null);
  });
  it("returns name_too_short for < 3 chars", () => {
    assert.equal(validateField("name", "Му"), "name_too_short");
  });
  it("returns name_too_long for > 100 chars", () => {
    assert.equal(validateField("name", "А".repeat(101)), "name_too_long");
  });
  it("returns null for exactly 3 chars (boundary)", () => {
    assert.equal(validateField("name", "Мух"), null);
  });
  it("returns name_forbidden_chars for digits", () => {
    assert.equal(validateField("name", "Мухаб123"), "name_forbidden_chars");
  });
  it("returns name_forbidden_chars for dots", () => {
    assert.equal(validateField("name", "Мухаббатхон А."), "name_forbidden_chars");
  });
  it("returns name_mixed_alphabets for mixed Cyrillic+Latin", () => {
    assert.equal(validateField("name", "Мухаббатхон Abduraxmanova"), "name_mixed_alphabets");
  });
  it("returns name_too_many_words for 4+ words", () => {
    assert.equal(
      validateField("name", "Мухаббатхон Абдурахманова Ботировна Кызы"),
      "name_too_many_words",
    );
  });
  it("trims spaces before validation", () => {
    assert.equal(validateField("name", "  Мухаббатхон  "), null);
  });
  it("handles single space (empty after trim)", () => {
    assert.equal(validateField("name", "   "), null);
  });
});

describe("validateField — age", () => {
  it("returns null for empty (not required)", () => {
    assert.equal(validateField("age", ""), null);
  });
  it("returns null for valid age", () => {
    assert.equal(validateField("age", "28"), null);
  });
  it("returns null for 0", () => {
    assert.equal(validateField("age", "0"), null);
  });
  it("returns null for 100", () => {
    assert.equal(validateField("age", "100"), null);
  });
  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("age", "abc"), "not_integer");
  });
  it("returns not_integer for decimal", () => {
    assert.equal(validateField("age", "28.5"), "not_integer");
  });
  it("returns age_range for > 100", () => {
    assert.equal(validateField("age", "101"), "age_range");
  });
  it("returns not_integer for negative", () => {
    assert.equal(validateField("age", "-1"), "not_integer");
  });
});

describe("validateField — height", () => {
  it("returns null for valid height", () => {
    assert.equal(validateField("height", "165"), null);
  });
  it("returns null for max boundary 250", () => {
    assert.equal(validateField("height", "250"), null);
  });
  it("returns height_range for > 250", () => {
    assert.equal(validateField("height", "251"), "height_range");
  });
  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("height", "tall"), "not_integer");
  });
});

describe("validateField — weight", () => {
  it("returns null for valid weight", () => {
    assert.equal(validateField("weight", "55"), null);
  });
  it("returns null for max boundary 200", () => {
    assert.equal(validateField("weight", "200"), null);
  });
  it("returns weight_range for > 200", () => {
    assert.equal(validateField("weight", "201"), "weight_range");
  });
  it("returns not_integer for non-numeric", () => {
    assert.equal(validateField("weight", "heavy"), "not_integer");
  });
});

describe("validateField — unknown field", () => {
  it("returns null for fields without validation rules", () => {
    assert.equal(validateField("city", "Ташкент"), null);
    assert.equal(validateField("blood_type", "II+"), null);
    assert.equal(validateField("children_count", "2"), null);
  });
});

describe("toTitleCase", () => {
  it("capitalizes each word", () => {
    assert.equal(toTitleCase("мухаббатхон абдурахманова"), "Мухаббатхон Абдурахманова");
  });
  it("handles single word", () => {
    assert.equal(toTitleCase("мухаббатхон"), "Мухаббатхон");
  });
  it("handles already capitalized", () => {
    assert.equal(toTitleCase("Мухаббатхон"), "Мухаббатхон");
  });
  it("handles Latin", () => {
    assert.equal(toTitleCase("muhabbatxon abduraxmanova"), "Muhabbatxon Abduraxmanova");
  });
  it("handles extra spaces", () => {
    assert.equal(toTitleCase("  мухаббатхон  абдурахманова  "), "Мухаббатхон Абдурахманова");
  });
  it("handles empty string", () => {
    assert.equal(toTitleCase(""), "");
  });
});

describe("validateAll", () => {
  it("returns empty array when all valid", () => {
    const fields = { name: "Мухаббатхон", age: "28", height: "165", weight: "55" };
    assert.deepEqual(validateAll(fields), []);
  });
  it("returns errors for invalid fields", () => {
    const fields = { name: "Му", age: "abc", height: "", weight: "" };
    const errors = validateAll(fields);
    assert.equal(errors.length, 2);
    assert.deepEqual(errors[0], { name: "name", errorKey: "name_too_short" });
    assert.deepEqual(errors[1], { name: "age", errorKey: "not_integer" });
  });
  it("skips fields not in input", () => {
    const fields = { name: "Мухаббатхон" };
    assert.deepEqual(validateAll(fields), []);
  });
});
