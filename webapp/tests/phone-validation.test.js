// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { PHONE_LENGTHS, validatePhoneNumber, validateUsername } from "../src/phone-validation.js";

describe("validatePhoneNumber", () => {
  it("returns phone_required for empty string", () => {
    assert.equal(validatePhoneNumber("", "UZ"), "phone_required");
  });

  it("returns phone_digits_only for non-digit input", () => {
    assert.equal(validatePhoneNumber("90abc", "UZ"), "phone_digits_only");
  });

  it("returns null for valid UZ number (9 digits)", () => {
    assert.equal(validatePhoneNumber("901234567", "UZ"), null);
  });

  it("returns phone_wrong_length for short UZ number", () => {
    assert.equal(validatePhoneNumber("90123", "UZ"), "phone_wrong_length");
  });

  it("returns phone_wrong_length for long UZ number", () => {
    assert.equal(validatePhoneNumber("9012345678", "UZ"), "phone_wrong_length");
  });

  it("validates KZ 10 digits", () => {
    assert.equal(validatePhoneNumber("7011234567", "KZ"), null);
    assert.equal(validatePhoneNumber("701123456", "KZ"), "phone_wrong_length");
  });

  it("validates MD 8 digits", () => {
    assert.equal(validatePhoneNumber("69123456", "MD"), null);
    assert.equal(validatePhoneNumber("691234567", "MD"), "phone_wrong_length");
  });

  it("returns null for unknown country code (no length check)", () => {
    assert.equal(validatePhoneNumber("12345", "XX"), null);
  });

  it("validates GE 9 digits", () => {
    assert.equal(validatePhoneNumber("571078522", "GE"), null);
    assert.equal(validatePhoneNumber("57107852", "GE"), "phone_wrong_length");
  });

  it("PHONE_LENGTHS has all 8 countries", () => {
    const codes = ["UZ", "KZ", "UA", "MD", "RU", "TR", "KG", "GE"];
    for (const code of codes) {
      assert.ok(PHONE_LENGTHS[code], `Missing PHONE_LENGTHS for ${code}`);
    }
  });
});

describe("validateUsername", () => {
  it("returns null for empty string (optional)", () => {
    assert.equal(validateUsername(""), null);
  });

  it("returns null for valid username", () => {
    assert.equal(validateUsername("user_name123"), null);
  });

  it("returns username_too_short for < 5 chars", () => {
    assert.equal(validateUsername("abcd"), "username_too_short");
  });

  it("returns null for exactly 5 chars", () => {
    assert.equal(validateUsername("abcde"), null);
  });

  it("returns username_too_long for > 32 chars", () => {
    assert.equal(validateUsername("a".repeat(33)), "username_too_long");
  });

  it("returns null for exactly 32 chars", () => {
    assert.equal(validateUsername("a".repeat(32)), null);
  });

  it("returns username_invalid_chars for special chars", () => {
    assert.equal(validateUsername("user@name"), "username_invalid_chars");
    assert.equal(validateUsername("user.name"), "username_invalid_chars");
    assert.equal(validateUsername("user name"), "username_invalid_chars");
  });

  it("allows underscores and digits", () => {
    assert.equal(validateUsername("_test_123_"), null);
  });
});
