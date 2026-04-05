// @ts-check
import { t } from "../../i18n.js";
import { el } from "../../utils/dom.js";
import { findCountry, formatPhone } from "../../utils/phone.js";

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
 * Create a single phone row element.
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

  row.appendChild(el("span", "phone-flag", findCountry(phone.country_code).flag));
  row.appendChild(el("span", "phone-number", formatPhone(phone.phone)));

  const badges = el("span", "phone-badges");
  if (phone.has_telegram) badges.appendChild(el("span", "phone-badge phone-badge-tg", "T"));
  if (phone.has_whatsapp) badges.appendChild(el("span", "phone-badge phone-badge-wa", "W"));
  row.appendChild(badges);

  return row;
}

/**
 * Create phone list section.
 * @param {PhoneData[]} initialPhones
 * @param {{ onPhoneTap?: (phone: PhoneData) => void, onAddTap?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, rerender: (phones: PhoneData[]) => void, destroy: () => void }}
 */
export function createPhoneList(initialPhones, callbacks = {}) {
  const controller = new AbortController();
  /** @type {PhoneData[]} */
  let phones = initialPhones;

  const container = el("div");
  container.appendChild(el("div", "section-label", t("Телефоны", "Telefonlar")));

  const group = el("div", "group");
  container.appendChild(group);

  /** Rebuild group contents from current phones via DocumentFragment. */
  function renderRows() {
    const fragment = document.createDocumentFragment();
    for (const phone of phones) {
      fragment.appendChild(createPhoneRow(phone));
    }
    if (phones.length < 5) {
      fragment.appendChild(el("div", "phone-add", t("➕ Добавить номер", "➕ Raqam qo'shish")));
    }
    group.replaceChildren(fragment);
  }

  renderRows();

  // Single event delegation listener for rows + add button
  group.addEventListener(
    "click",
    (e) => {
      const target = /** @type {HTMLElement} */ (e.target);
      const row = target.closest(".phone-row");
      if (row) {
        const id = Number(/** @type {HTMLElement} */ (row).dataset.phoneId);
        const phone = phones.find((p) => p.id === id);
        if (phone) callbacks.onPhoneTap?.(phone);
        return;
      }
      if (target.closest(".phone-add")) {
        callbacks.onAddTap?.();
      }
    },
    { signal: controller.signal },
  );

  return {
    el: container,
    /** @param {PhoneData[]} newPhones */
    rerender(newPhones) {
      phones = newPhones;
      renderRows();
    },
    destroy() {
      controller.abort();
    },
  };
}
