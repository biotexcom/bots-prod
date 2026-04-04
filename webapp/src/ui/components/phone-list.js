// @ts-check

import { COUNTRY_CODES, t } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * @typedef {{
 *   id: number,
 *   phone: string,
 *   country_code: string,
 *   is_primary: boolean,
 *   has_telegram: boolean,
 *   telegram_username: string | null,
 *   has_whatsapp: boolean
 * }} PhoneData
 */

/**
 * Format phone for display: +998901234567 → +998 90 123 45 67
 * @param {string} phone
 * @returns {string}
 */
function formatPhone(phone) {
  const clean = phone.replace(/\D/g, "");
  if (clean.length <= 5) return phone;
  return phone.replace(/(\+\d{1,3})(\d{2})(\d{3})(\d{2})(\d{2})/, "$1 $2 $3 $4 $5");
}

/**
 * Find country entry by code.
 * @param {string} code
 */
function findCountry(code) {
  return COUNTRY_CODES.find((c) => c.code === code) ?? COUNTRY_CODES[0];
}

/**
 * Create a single phone row.
 * @param {PhoneData} phone
 * @returns {HTMLElement}
 */
function createPhoneRow(phone) {
  const row = el("div", "phone-row");
  row.dataset.phoneId = String(phone.id);

  if (phone.is_primary) {
    row.appendChild(el("span", "phone-primary", "⭐"));
  } else {
    row.appendChild(el("span", "phone-primary-spacer"));
  }

  const country = findCountry(phone.country_code);
  row.appendChild(el("span", "phone-flag", country.flag));
  row.appendChild(el("span", "phone-number", formatPhone(phone.phone)));

  const badges = el("span", "phone-badges");
  if (phone.has_telegram) {
    badges.appendChild(el("span", "phone-badge phone-badge-tg", "T"));
  }
  if (phone.has_whatsapp) {
    badges.appendChild(el("span", "phone-badge phone-badge-wa", "W"));
  }
  row.appendChild(badges);

  return row;
}

/**
 * Create phone list section.
 * @param {PhoneData[]} phones
 * @param {{ onPhoneTap?: (phone: PhoneData) => void, onAddTap?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createPhoneList(phones, callbacks = {}) {
  const controller = new AbortController();
  const container = el("div");

  const label = el("div", "section-label", t("Телефоны", "Telefonlar"));
  container.appendChild(label);

  const group = el("div", "group");

  for (const phone of phones) {
    group.appendChild(createPhoneRow(phone));
  }

  if (phones.length < 5) {
    const addBtn = el("div", "phone-add", t("➕ Добавить номер", "➕ Raqam qo'shish"));
    group.appendChild(addBtn);
    addBtn.addEventListener("click", () => callbacks.onAddTap?.(), { signal: controller.signal });
  }

  container.appendChild(group);

  group.addEventListener(
    "click",
    (e) => {
      const row = /** @type {HTMLElement} */ (e.target).closest(".phone-row");
      if (!row) return;
      const id = Number(row.dataset.phoneId);
      const phone = phones.find((p) => p.id === id);
      if (phone) callbacks.onPhoneTap?.(phone);
    },
    { signal: controller.signal },
  );

  return {
    el: container,
    destroy() {
      controller.abort();
    },
  };
}
