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
 * Format phone for display: +998901234567 → +998 90 123 45 67
 * @param {string} phone
 * @returns {string}
 */
export function formatPhone(phone) {
  const clean = phone.replace(/\D/g, "");
  if (clean.length <= 5) return phone;
  return phone.replace(/(\+\d{1,3})(\d{2})(\d{3})(\d{2})(\d{2})/, "$1 $2 $3 $4 $5");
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
