// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  applyPhoneMask,
  assemblePhone,
  findCountry,
  formatPhone,
  getPhonePlaceholder,
  stripDialCode,
} from "../src/utils/phone.js";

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

  it("formats GE number", () => {
    assert.equal(formatPhone("+995571078522", "GE"), "+995 571 078-522");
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

describe("applyPhoneMask", () => {
  // UZ: [2, 3, 2, 2] → "90 123-45-67"
  it("formats full UZ number", () => {
    assert.equal(applyPhoneMask("901234567", "UZ"), "90 123-45-67");
  });

  it("formats partial UZ — 2 digits (first group only)", () => {
    assert.equal(applyPhoneMask("90", "UZ"), "90");
  });

  it("formats partial UZ — 3 digits (into second group)", () => {
    assert.equal(applyPhoneMask("901", "UZ"), "90 1");
  });

  it("formats partial UZ — 5 digits (full second group)", () => {
    assert.equal(applyPhoneMask("90123", "UZ"), "90 123");
  });

  it("formats partial UZ — 6 digits (into third group)", () => {
    assert.equal(applyPhoneMask("901234", "UZ"), "90 123-4");
  });

  it("formats partial UZ — 7 digits (full third group)", () => {
    assert.equal(applyPhoneMask("9012345", "UZ"), "90 123-45");
  });

  it("formats partial UZ — 8 digits (into fourth group)", () => {
    assert.equal(applyPhoneMask("90123456", "UZ"), "90 123-45-6");
  });

  it("formats single digit UZ", () => {
    assert.equal(applyPhoneMask("9", "UZ"), "9");
  });

  // RU: [3, 3, 2, 2] → "999 123-45-67"
  it("formats full RU number", () => {
    assert.equal(applyPhoneMask("9991234567", "RU"), "999 123-45-67");
  });

  it("formats partial RU — 3 digits (first group only)", () => {
    assert.equal(applyPhoneMask("999", "RU"), "999");
  });

  it("formats partial RU — 4 digits (into second group)", () => {
    assert.equal(applyPhoneMask("9991", "RU"), "999 1");
  });

  it("formats partial RU — 6 digits (full second group)", () => {
    assert.equal(applyPhoneMask("999123", "RU"), "999 123");
  });

  // KZ: [3, 3, 2, 2] — same pattern as RU
  it("formats full KZ number", () => {
    assert.equal(applyPhoneMask("7001234567", "KZ"), "700 123-45-67");
  });

  // MD: [2, 3, 3] → "69 123-456"
  it("formats full MD number", () => {
    assert.equal(applyPhoneMask("69123456", "MD"), "69 123-456");
  });

  it("formats partial MD — 5 digits", () => {
    assert.equal(applyPhoneMask("69123", "MD"), "69 123");
  });

  // GE: [3, 3, 3] → "571 078-522"
  it("applies GE mask", () => {
    assert.equal(applyPhoneMask("571078522", "GE"), "571 078-522");
  });

  // KG: [3, 3, 3] → "700 123-456"
  it("formats full KG number", () => {
    assert.equal(applyPhoneMask("700123456", "KG"), "700 123-456");
  });

  // TR: [3, 3, 2, 2] → "532 123-45-67"
  it("formats full TR number", () => {
    assert.equal(applyPhoneMask("5321234567", "TR"), "532 123-45-67");
  });

  // UA: [2, 3, 2, 2] → "93 987-65-43"
  it("formats full UA number", () => {
    assert.equal(applyPhoneMask("939876543", "UA"), "93 987-65-43");
  });

  // Unknown country falls back to [2, 3, 2, 2]
  it("uses default mask for unknown country", () => {
    assert.equal(applyPhoneMask("901234567", "XX"), "90 123-45-67");
  });

  // Edge cases
  it("returns empty for empty string", () => {
    assert.equal(applyPhoneMask("", "UZ"), "");
  });

  it("returns empty for non-digit string", () => {
    assert.equal(applyPhoneMask("abc", "UZ"), "");
  });

  it("strips non-digit characters from input", () => {
    assert.equal(applyPhoneMask("90-123", "UZ"), "90 123");
  });

  it("handles excess digits beyond mask length", () => {
    // UZ mask total = 2+3+2+2 = 9 digits, input has 11
    assert.equal(applyPhoneMask("90123456789", "UZ"), "90 123-45-67-89");
  });
});

describe("getPhonePlaceholder", () => {
  // UZ: [2, 3, 2, 2]
  it("returns UZ placeholder", () => {
    assert.equal(getPhonePlaceholder("UZ"), "XX XXX-XX-XX");
  });

  // RU: [3, 3, 2, 2]
  it("returns RU placeholder", () => {
    assert.equal(getPhonePlaceholder("RU"), "XXX XXX-XX-XX");
  });

  // KZ: [3, 3, 2, 2]
  it("returns KZ placeholder", () => {
    assert.equal(getPhonePlaceholder("KZ"), "XXX XXX-XX-XX");
  });

  // UA: [2, 3, 2, 2]
  it("returns UA placeholder", () => {
    assert.equal(getPhonePlaceholder("UA"), "XX XXX-XX-XX");
  });

  // MD: [2, 3, 3]
  it("returns MD placeholder", () => {
    assert.equal(getPhonePlaceholder("MD"), "XX XXX-XXX");
  });

  // TR: [3, 3, 2, 2]
  it("returns TR placeholder", () => {
    assert.equal(getPhonePlaceholder("TR"), "XXX XXX-XX-XX");
  });

  // GE: [3, 3, 3]
  it("returns GE placeholder", () => {
    assert.equal(getPhonePlaceholder("GE"), "XXX XXX-XXX");
  });

  // KG: [3, 3, 3]
  it("returns KG placeholder", () => {
    assert.equal(getPhonePlaceholder("KG"), "XXX XXX-XXX");
  });

  // Unknown country falls back to [2, 3, 2, 2]
  it("returns default placeholder for unknown country", () => {
    assert.equal(getPhonePlaceholder("XX"), "XX XXX-XX-XX");
  });
});
