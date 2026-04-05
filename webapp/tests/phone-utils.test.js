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
  it("formats UZ number", () => {
    assert.equal(formatPhone("+998901234567"), "+998 90 123 45 67");
  });

  it("returns short numbers unchanged", () => {
    assert.equal(formatPhone("+998"), "+998");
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
