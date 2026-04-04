// webapp/src/validation.js
// @ts-check

const CYRILLIC = /[а-яёА-ЯЁ]/;
const LATIN = /[a-zA-Z]/;
const LETTERS_AND_SPACES = /^[a-zA-Zа-яёА-ЯЁ\s]+$/;

/**
 * Validate a name field value.
 * @param {string} value — trimmed input
 * @returns {string | null} — error key or null
 */
function validateName(value) {
  if (value === "") return null;
  if (value.length < 3) return "name_too_short";
  if (value.length > 100) return "name_too_long";
  if (!LETTERS_AND_SPACES.test(value)) return "name_forbidden_chars";
  if (CYRILLIC.test(value) && LATIN.test(value)) return "name_mixed_alphabets";
  const words = value.split(/\s+/).filter(Boolean);
  if (words.length > 3) return "name_too_many_words";
  return null;
}

/**
 * Validate an integer field value within a range.
 * @param {string} value — raw input
 * @param {number} min
 * @param {number} max
 * @param {string} rangeKey — error key for out-of-range
 * @returns {string | null}
 */
function validateInteger(value, min, max, rangeKey) {
  if (value === "") return null;
  if (!/^\d+$/.test(value)) return "not_integer";
  const n = Number(value);
  if (n < min || n > max) return rangeKey;
  return null;
}

/** @type {Record<string, (value: string) => string | null>} */
const RULES = {
  name: validateName,
  age: (v) => validateInteger(v, 0, 100, "age_range"),
  height: (v) => validateInteger(v, 0, 250, "height_range"),
  weight: (v) => validateInteger(v, 0, 200, "weight_range"),
};

/**
 * Title Case: capitalize first letter of each word, collapse spaces.
 * @param {string} value
 * @returns {string}
 */
export function toTitleCase(value) {
  return value
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(" ");
}

/**
 * Validate a single field.
 * @param {string} name — field name
 * @param {string} value — raw input value
 * @returns {string | null} — error key from ERRORS or null
 */
export function validateField(name, value) {
  const rule = RULES[name];
  if (!rule) return null;
  const trimmed = name === "name" ? value.trim() : value;
  return rule(trimmed);
}

/**
 * Validate all fields. Returns array of errors (empty = valid).
 * @param {Record<string, string>} fields — { name: value, ... }
 * @returns {{ name: string, errorKey: string }[]}
 */
export function validateAll(fields) {
  /** @type {{ name: string, errorKey: string }[]} */
  const errors = [];
  for (const [name, value] of Object.entries(fields)) {
    const errorKey = validateField(name, value);
    if (errorKey) errors.push({ name, errorKey });
  }
  return errors;
}
