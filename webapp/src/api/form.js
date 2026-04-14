// @ts-check
import { apiCall } from "./client.js";

/**
 * @typedef {{ id: number, phone: string, country_code: string, is_primary: boolean, has_telegram: boolean, telegram_username: string | null, has_whatsapp: boolean }} PhoneData
 */

/**
 * Form data returned by GET /form/{id}.
 * @typedef {{
 *   name: string | null,
 *   city: string | null,
 *   age: number | null,
 *   height: number | null,
 *   weight: number | null,
 *   children_count: number | null,
 *   cesarean_count: number | null,
 *   blood_type: string | null,
 *   phones: PhoneData[]
 * }} FormDataResponse
 */

/**
 * Fetch contact form data.
 * @param {number} contactId
 * @returns {Promise<FormDataResponse>}
 */
export function getForm(contactId) {
  return /** @type {Promise<FormDataResponse>} */ (apiCall(`/form/${contactId}`));
}

/**
 * Save contact form data.
 * @param {number} contactId
 * @param {Record<string, unknown>} data
 * @returns {Promise<{ok: boolean}>}
 */
export function updateForm(contactId, data) {
  return /** @type {Promise<{ok: boolean}>} */ (
    apiCall(`/form/${contactId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    })
  );
}

/**
 * Create a new contact with form data.
 * @param {Record<string, unknown>} data
 * @returns {Promise<{contact_id: number}>}
 */
export function createContact(data) {
  return /** @type {Promise<{contact_id: number}>} */ (
    apiCall("/contact", {
      method: "POST",
      body: JSON.stringify(data),
    })
  );
}
