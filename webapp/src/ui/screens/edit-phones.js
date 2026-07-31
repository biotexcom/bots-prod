// @ts-check

import { t } from "../../i18n.js";
import { createPhoneManager, MAX_PHONES } from "../../phone-manager.js";
import { formatPhone } from "../../utils/phone.js";
import { createCell } from "../components/ios-cell.js";
import { createSection } from "../components/ios-section.js";
import { createIcon } from "../icons.js";
import { createPhoneBadges } from "./edit-badges.js";

/**
 * @typedef {{ id: number, phone: string, country_code: string, is_primary: boolean, has_telegram: boolean, telegram_username: string | null, has_whatsapp: boolean }} PhoneData
 */

/**
 * Create the phones section with phone rows, badges, footer, and rerenderPhones.
 * @param {PhoneData[]} phones - initial phone data
 * @param {{ onPhoneTap?: (phone: PhoneData) => void, onPhoneAdd?: () => void }} callbacks
 * @param {AbortSignal} signal - for cleanup
 * @returns {{ section: ReturnType<typeof createSection>, phoneManager: ReturnType<typeof createPhoneManager>, phoneFooterRow: HTMLElement, rerenderPhones: () => void, destroyPhoneCells: () => void }}
 */
export function createPhoneSection(phones, callbacks, signal) {
  const { onPhoneTap, onPhoneAdd } = callbacks;

  const section = createSection(t("Телефоны", "Telefonlar"));

  const phoneManager = createPhoneManager(phones);
  /** @type {Array<{ destroy: () => void }>} */
  let phoneCells = [];

  // Phone footer row: "2 из 10" left + "Добавить телефон" right
  const phoneFooterRow = document.createElement("div");
  phoneFooterRow.style.cssText =
    "display:flex;justify-content:space-between;align-items:center;padding:6px calc(var(--ios-section-inset) + var(--ios-cell-padding-h)) 0";

  const phoneCount = document.createElement("span");
  phoneCount.className = "ios-section-footer";
  phoneCount.style.padding = "0";

  const addPhoneLink = document.createElement("button");
  addPhoneLink.type = "button";
  addPhoneLink.className = "ios-text-btn";
  addPhoneLink.textContent = t("Добавить телефон", "Telefon qo'shish");
  addPhoneLink.addEventListener("click", () => onPhoneAdd?.(), { signal });

  phoneFooterRow.appendChild(phoneCount);
  phoneFooterRow.appendChild(addPhoneLink);

  function rerenderPhones() {
    for (const c of phoneCells) c.destroy();
    phoneCells = [];
    section.section.textContent = "";

    const currentPhones = phoneManager.getPhones();
    const fragment = document.createDocumentFragment();

    for (const phone of currentPhones) {
      const label = formatPhone(phone.phone, phone.country_code);

      const row = createCell({
        label,
        icon: createIcon("phone"),
        chevron: true,
        onClick() {
          onPhoneTap?.(phone);
        },
      });

      // Insert star + T/W badges before chevron
      const badges = createPhoneBadges(phone);
      if (badges) {
        const chevron = row.el.querySelector(".ios-cell__chevron");
        if (chevron) {
          row.el.insertBefore(badges, chevron);
        } else {
          row.el.appendChild(badges);
        }
      }

      phoneCells.push(row);
      fragment.appendChild(row.el);
    }

    section.section.appendChild(fragment);

    // Footer row: count + add link
    addPhoneLink.style.display = phoneManager.canAdd() ? "" : "none";
    const total = currentPhones.length;
    // Word order differs per language: RU "2 из 10", UZ "10 tadan 2 ta".
    // The number comes from MAX_PHONES — a hardcoded one lied to the manager
    // the moment the cap moved (it still said «из 5» after the cap became 10).
    phoneCount.textContent =
      total > 0 ? t(`${total} из ${MAX_PHONES}`, `${MAX_PHONES} tadan ${total} ta`) : "";
  }

  rerenderPhones();

  return {
    section,
    phoneManager,
    phoneFooterRow,
    rerenderPhones,
    destroyPhoneCells() {
      for (const c of phoneCells) c.destroy();
    },
  };
}
