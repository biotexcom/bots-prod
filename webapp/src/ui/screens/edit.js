// @ts-check

import {
  BLOOD_TYPE_DISPLAY_UZ,
  BLOOD_TYPES,
  CITIES_RU,
  CITIES_UZ,
  ERRORS,
  getLang,
  t,
} from "../../i18n.js";
import { el } from "../../utils/dom.js";
import { validateField } from "../../validation.js";
import { createField } from "../components/field.js";
import { createPhoneList } from "../components/phone-list.js";
import { createPhoneSheet } from "../components/phone-sheet.js";
import { createSelectField } from "../components/select-field.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/**
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function cityOptions() {
  const lang = getLang();
  const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
  return CITIES_RU.map((val, i) => ({ value: val, label: labels[i] }));
}

/**
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function bloodTypeOptions() {
  const lang = getLang();
  return BLOOD_TYPES.map((val) => {
    const label = lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val;
    return { value: val, label };
  });
}

/**
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function childrenOptions() {
  return Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * @returns {import("../components/select-field.js").SelectOption[]}
 */
function cesareanOptions() {
  return Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * Create the edit form screen.
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createEditScreen(data) {
  /** @type {Array<{ destroy: () => void }>} */
  const components = [];
  const controller = new AbortController();
  const container = el("div");

  const formBody = el("div", "form-body");

  // --- Section 1: Contact fields ---
  formBody.appendChild(el("div", "section-label", t("Контактные данные", "Kontakt ma'lumotlari")));
  const fieldsGroup = el("div", "group");

  const nameField = createField("name", data.name, { enterkeyhint: "next" });
  components.push(nameField);
  fieldsGroup.appendChild(nameField.el);

  const cityField = createSelectField("city", data.city, cityOptions());
  components.push(cityField);
  fieldsGroup.appendChild(cityField.el);

  const ageField = createField("age", data.age, { inputmode: "numeric", enterkeyhint: "next" });
  components.push(ageField);
  fieldsGroup.appendChild(ageField.el);

  const heightField = createField("height", data.height, {
    inputmode: "numeric",
    enterkeyhint: "next",
  });
  components.push(heightField);
  fieldsGroup.appendChild(heightField.el);

  const weightField = createField("weight", data.weight, {
    inputmode: "numeric",
    enterkeyhint: "next",
  });
  components.push(weightField);
  fieldsGroup.appendChild(weightField.el);

  const childrenField = createSelectField("children_count", data.children_count, childrenOptions());
  components.push(childrenField);
  fieldsGroup.appendChild(childrenField.el);

  const cesareanField = createSelectField("cesarean_count", data.cesarean_count, cesareanOptions());
  components.push(cesareanField);
  fieldsGroup.appendChild(cesareanField.el);

  const bloodField = createSelectField("blood_type", data.blood_type, bloodTypeOptions());
  components.push(bloodField);
  fieldsGroup.appendChild(bloodField.el);

  formBody.appendChild(fieldsGroup);

  /** @type {Record<string, ReturnType<typeof createField>>} */
  const textFields = { name: nameField, age: ageField, height: heightField, weight: weightField };

  // --- Section 2: Phones ---
  const phoneList = createPhoneList(data.phones, {
    onPhoneTap(phone) {
      openSheet(phone, "edit");
    },
    onAddTap() {
      openSheet(undefined, "add");
    },
  });
  components.push(phoneList);
  formBody.appendChild(phoneList.el);

  container.appendChild(formBody);

  // Validate on blur — show error when user leaves a text field
  formBody.addEventListener(
    "focusout",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field) return;
      const errorKey = validateField(input.name, input.value);
      if (errorKey) {
        field.showError(ERRORS[errorKey]?.[getLang()] ?? errorKey);
      } else {
        field.clearError();
      }
    },
    { signal: controller.signal },
  );

  // Clear error on input — re-validate while user types to clear error
  formBody.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field || !input.classList.contains("invalid")) return;
      const errorKey = validateField(input.name, input.value);
      if (!errorKey) field.clearError();
    },
    { signal: controller.signal },
  );

  /** @type {ReturnType<typeof createPhoneSheet> | null} */
  let currentSheet = null;

  /**
   * @param {PhoneData | undefined} phone
   * @param {"edit" | "add"} mode
   */
  function openSheet(phone, mode) {
    currentSheet?.destroy();
    currentSheet?.el.remove();
    currentSheet?.overlay.remove();

    const sheet = createPhoneSheet(
      { phone, mode },
      {
        onClose() {
          currentSheet?.el.remove();
          currentSheet?.overlay.remove();
          currentSheet = null;
        },
      },
    );
    currentSheet = sheet;
    document.body.appendChild(sheet.overlay);
    document.body.appendChild(sheet.el);

    requestAnimationFrame(() => sheet.open());
  }

  return {
    el: container,
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
      currentSheet?.destroy();
      currentSheet?.el.remove();
      currentSheet?.overlay.remove();
    },
  };
}
