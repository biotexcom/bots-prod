// @ts-check

/**
 * @typedef {{ id: number, phone: string, country_code: string, is_primary: boolean, has_telegram: boolean, telegram_username: string | null, has_whatsapp: boolean }} PhoneData
 */

/**
 * @typedef {{
 *   phone: string,
 *   country_code: string,
 *   is_primary: boolean,
 *   has_telegram: boolean,
 *   telegram_username: string | null,
 *   has_whatsapp: boolean,
 * }} PhonePayload
 */

/**
 * Ten numbers per card is the ceiling (LOCKED §7). Mirrored by the DB trigger
 * (migration 024), both request schemas, contact_form_service.MAX_PHONES AND
 * the user-facing PHONE_ERRORS.too_many_phones text in i18n.js — five sites.
 */
export const MAX_PHONES = 10;

let nextTempId = -1;

/**
 * Serialize phones for dirty comparison (sorted, no id).
 * @param {PhoneData[]} list
 * @returns {string}
 */
function serialize(list) {
  const cleaned = list.map((p) => ({
    phone: p.phone,
    country_code: p.country_code,
    is_primary: p.is_primary,
    has_telegram: p.has_telegram,
    telegram_username: p.telegram_username,
    has_whatsapp: p.has_whatsapp,
  }));
  cleaned.sort((a, b) => a.phone.localeCompare(b.phone));
  return JSON.stringify(cleaned);
}

/**
 * Create phone list state manager.
 * @param {PhoneData[]} initialPhones
 */
export function createPhoneManager(initialPhones) {
  /** @type {PhoneData[]} */
  let phones = initialPhones.map((p) => ({ ...p }));
  const snapshot = serialize(initialPhones);

  return {
    /** @returns {PhoneData[]} */
    getPhones() {
      return phones.map((p) => ({ ...p }));
    },

    /** @returns {boolean} */
    canAdd() {
      return phones.length < MAX_PHONES;
    },

    /**
     * @param {number} id
     * @returns {boolean}
     */
    canDelete(id) {
      const phone = phones.find((p) => p.id === id);
      if (!phone || phone.is_primary) return false;
      return phones.length > 1;
    },

    /**
     * Add a new phone. Auto-primary if first.
     * @param {PhonePayload} data
     */
    add(data) {
      if (phones.length >= MAX_PHONES) return;
      const isPrimary = phones.length === 0 || data.is_primary;
      phones.push({ ...data, id: nextTempId--, is_primary: isPrimary });
    },

    /**
     * Update an existing phone by ID.
     * @param {number} id
     * @param {PhonePayload} data
     */
    update(id, data) {
      const idx = phones.findIndex((p) => p.id === id);
      if (idx === -1) return;
      phones[idx] = { ...phones[idx], ...data, id };
    },

    /**
     * Remove a phone by ID. No-op if can't delete.
     * @param {number} id
     */
    remove(id) {
      if (!this.canDelete(id)) return;
      phones = phones.filter((p) => p.id !== id);
    },

    /**
     * Set a phone as primary. Un-primaries all others.
     * @param {number} id
     */
    makePrimary(id) {
      for (const p of phones) {
        p.is_primary = p.id === id;
      }
    },

    /** @returns {boolean} */
    isDirty() {
      return serialize(phones) !== snapshot;
    },

    /**
     * Phones for API payload (strips id).
     * @returns {PhonePayload[]}
     */
    getPayload() {
      return phones.map((p) => ({
        phone: p.phone,
        country_code: p.country_code,
        is_primary: p.is_primary,
        has_telegram: p.has_telegram,
        telegram_username: p.telegram_username,
        has_whatsapp: p.has_whatsapp,
      }));
    },
  };
}
