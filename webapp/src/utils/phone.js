// @ts-check
import { COUNTRY_CODES } from "../i18n.js";

/**
 * Find country entry by ISO code.
 * @param {string} code
 * @returns {{ code: string, dial: string, flag: string }}
 */
export function findCountry(code) {
  return COUNTRY_CODES.find((c) => c.code === code) ?? COUNTRY_CODES[0];
}

/**
 * Phone format masks per country code.
 * Each group is a number of local digits to take. Joined with "-" between groups, space after dial code.
 * @type {Record<string, number[]>}
 */
const FORMAT_MASKS = {
  UZ: [2, 3, 2, 2], // +998 93 987-65-43
  RU: [3, 3, 2, 2], // +7 999 123-45-67
  KZ: [3, 3, 2, 2], // +7 700 123-45-67
  UA: [2, 3, 2, 2], // +380 93 987-65-43
  MD: [2, 3, 3], // +373 69 123-456
  TR: [3, 3, 2, 2], // +90 532 123-45-67
  KG: [3, 3, 3], // +996 700 123-456
  GE: [3, 3, 3], // +995 571 078-522
};

/**
 * Format phone for display using country-specific mask.
 * @param {string} phone — full international (+998901234567)
 * @param {string} [countryCode] — ISO code for formatting
 * @returns {string}
 */
export function formatPhone(phone, countryCode) {
  const country = countryCode ? findCountry(countryCode) : null;
  const dial = country?.dial ?? "";

  // Strip dial code to get local digits
  let local = phone;
  if (dial && phone.startsWith(dial)) {
    local = phone.slice(dial.length);
  } else {
    // Try stripping + and numeric prefix
    const clean = phone.replace(/\D/g, "");
    if (clean.length <= 5) return phone;
    // Fallback: simple spacing
    return phone.replace(/(\+\d{1,3})(\d{2})(\d{3})(\d{2})(\d{2})/, "$1 $2 $3-$4-$5");
  }

  if (!local) return dial;

  const mask = FORMAT_MASKS[countryCode ?? ""] ?? [2, 3, 2, 2];
  const parts = [];
  let pos = 0;
  for (const len of mask) {
    if (pos >= local.length) break;
    parts.push(local.slice(pos, pos + len));
    pos += len;
  }
  if (pos < local.length) parts.push(local.slice(pos));

  // First group separated by space, rest by dashes
  const [first, ...rest] = parts;
  const formatted = rest.length > 0 ? `${first} ${rest.join("-")}` : first;
  return `${dial} ${formatted}`;
}

/**
 * Apply phone mask to digits as user types (e.g. "901234567" → "90 123-45-67").
 * @param {string} digits — raw digits only
 * @param {string} countryCode
 * @returns {string}
 */
export function applyPhoneMask(digits, countryCode) {
  const clean = digits.replace(/\D/g, "");
  if (!clean) return "";
  const mask = FORMAT_MASKS[countryCode] ?? [2, 3, 2, 2];
  const parts = [];
  let pos = 0;
  for (const len of mask) {
    if (pos >= clean.length) break;
    parts.push(clean.slice(pos, pos + len));
    pos += len;
  }
  if (pos < clean.length) parts.push(clean.slice(pos));
  const [first, ...rest] = parts;
  return rest.length > 0 ? `${first} ${rest.join("-")}` : first;
}

/**
 * Get phone placeholder mask for a country (e.g. "XX XXX-XX-XX").
 * @param {string} countryCode
 * @returns {string}
 */
export function getPhonePlaceholder(countryCode) {
  const mask = FORMAT_MASKS[countryCode] ?? [2, 3, 2, 2];
  const groups = mask.map((len) => "X".repeat(len));
  const [first, ...rest] = groups;
  return rest.length > 0 ? `${first} ${rest.join("-")}` : first;
}

/**
 * Build full international phone from country code + local digits.
 * @param {string} countryCode
 * @param {string} localDigits
 * @returns {string}
 */
export function assemblePhone(countryCode, localDigits) {
  return `${findCountry(countryCode).dial}${localDigits}`;
}

/**
 * Strip dial code prefix to get local digits.
 * @param {string} phone — full international (+998901234567)
 * @param {string} countryCode
 * @returns {string}
 */
export function stripDialCode(phone, countryCode) {
  const dial = findCountry(countryCode).dial.replace("+", "");
  return phone.replace(`+${dial}`, "").trim();
}
