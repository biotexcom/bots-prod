// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { assemblePhone, findCountry, formatPhone, stripDialCode } from "../src/utils/phone.js";

describe("findCountry", () => {
  it("finds UZ by code", () => {
    const c = findCountry("UZ");
    assert.equal(c.dial, "+998");
    assert.equal(c.flag, "🇺🇿");
  });

  it("returns first (UZ) for unknown code", () => {
    const c = findCountry("XX");
    assert.equal(c.code, "UZ");
  });
});

describe("formatPhone", () => {
  it("formats UZ number with country code", () => {
    assert.equal(formatPhone("+998901234567", "UZ"), "+998 90 123-45-67");
  });

  it("formats RU number", () => {
    assert.equal(formatPhone("+79991234567", "RU"), "+7 999 123-45-67");
  });

  it("formats UA number", () => {
    assert.equal(formatPhone("+380939876543", "UA"), "+380 93 987-65-43");
  });

  it("formats KG number", () => {
    assert.equal(formatPhone("+996700123456", "KG"), "+996 700 123-456");
  });

  it("formats MD number", () => {
    assert.equal(formatPhone("+37369123456", "MD"), "+373 69 123-456");
  });

  it("returns dial code for short numbers", () => {
    assert.equal(formatPhone("+998", "UZ"), "+998");
  });

  it("fallback without country code", () => {
    const result = formatPhone("+998901234567");
    assert.ok(result.includes("+998"));
  });
});

describe("assemblePhone", () => {
  it("combines dial code + digits", () => {
    assert.equal(assemblePhone("UZ", "901234567"), "+998901234567");
  });

  it("works for KZ", () => {
    assert.equal(assemblePhone("KZ", "7011234567"), "+77011234567");
  });
});

describe("stripDialCode", () => {
  it("strips UZ dial code", () => {
    assert.equal(stripDialCode("+998901234567", "UZ"), "901234567");
  });

  it("strips KZ dial code", () => {
    assert.equal(stripDialCode("+77011234567", "KZ"), "7011234567");
  });
});
