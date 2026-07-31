// @ts-check

/** Expected local digit count per country code. */
export const PHONE_LENGTHS = /** @type {Record<string, number>} */ ({
  UZ: 9,
  KZ: 10,
  UA: 9,
  MD: 8,
  RU: 10,
  TR: 10,
  KG: 9,
  GE: 9,
});

/**
 * Validate local phone digits for a country.
 * @param {string} digits — local part only (no dial code)
 * @param {string} countryCode — ISO alpha-2
 * @returns {string | null} — error key or null
 */
export function validatePhoneNumber(digits, countryCode) {
  if (digits === "") return "phone_required";
  if (!/^\d+$/.test(digits)) return "phone_digits_only";
  const expected = PHONE_LENGTHS[countryCode];
  if (expected && digits.length !== expected) return "phone_wrong_length";
  return null;
}

/**
 * Validate Telegram username (without @ prefix).
 * @param {string} value
 * @returns {string | null} — error key or null
 */
export function validateUsername(value) {
  if (value === "") return null;
  if (!/^[a-zA-Z0-9_]+$/.test(value)) return "username_invalid_chars";
  if (value.length < 5) return "username_too_short";
  if (value.length > 32) return "username_too_long";
  return null;
}
