// @ts-check

import { createDirtyTracker } from "../../form-tracker.js";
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
import { toTitleCase, validateAll, validateField } from "../../validation.js";
import { createField } from "../components/field.js";
import { createSelectField } from "../components/select-field.js";
import { createPhoneSection } from "./edit-phones.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/** @returns {import("../components/select-field.js").SelectOption[]} */
function cityOptions() {
  const lang = getLang();
  const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
  return CITIES_RU.map((val, i) => ({ value: val, label: labels[i] }));
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function bloodTypeOptions() {
  const lang = getLang();
  return BLOOD_TYPES.map((val) => {
    const label = lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val;
    return { value: val, label };
  });
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function childrenOptions() {
  return Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/** @returns {import("../components/select-field.js").SelectOption[]} */
function cesareanOptions() {
  return Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) }));
}

/**
 * Create the edit form screen.
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @returns {{ el: HTMLElement, validate: () => boolean, isDirty: () => boolean, getFormData: () => Record<string, unknown>, setDisabled: (disabled: boolean) => void, destroy: () => void }}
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
    enterkeyhint: "done",
  });
  components.push(weightField);
  fieldsGroup.appendChild(weightField.el);

  const childrenField = createSelectField("children_count", data.children_count, childrenOptions());
  components.push(childrenField);
  fieldsGroup.appendChild(childrenField.el);

  const cesareanField = createSelectField(
    "cesarean_count",
    data.cesarean_count,
    cesareanOptions(),
  );
  components.push(cesareanField);
  fieldsGroup.appendChild(cesareanField.el);

  const bloodField = createSelectField("blood_type", data.blood_type, bloodTypeOptions());
  components.push(bloodField);
  fieldsGroup.appendChild(bloodField.el);

  formBody.appendChild(fieldsGroup);

  /** @type {Record<string, ReturnType<typeof createField>>} */
  const textFields = { name: nameField, age: ageField, height: heightField, weight: weightField };

  /** @type {Record<string, string>} */
  const initialValues = {
    name: data.name ?? "",
    city: data.city ?? "",
    age: data.age != null ? String(data.age) : "",
    height: data.height != null ? String(data.height) : "",
    weight: data.weight != null ? String(data.weight) : "",
    children_count: data.children_count != null ? String(data.children_count) : "",
    cesarean_count: data.cesarean_count != null ? String(data.cesarean_count) : "",
    blood_type: data.blood_type ?? "",
  };
  const dirtyTracker = createDirtyTracker(initialValues);

  // --- Section 2: Phones ---
  const phoneSection = createPhoneSection(data.phones);
  components.push(phoneSection);
  formBody.appendChild(phoneSection.el);

  container.appendChild(formBody);

  // --- Validation on blur ---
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

  // Clear error on input
  formBody.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field || !input.classList.contains("invalid")) return;
      if (!validateField(input.name, input.value)) field.clearError();
    },
    { signal: controller.signal },
  );

  /** @returns {Record<string, string>} */
  function getCurrentValues() {
    return {
      name: nameField.input.value,
      city: cityField.select.value,
      age: ageField.input.value,
      height: heightField.input.value,
      weight: weightField.input.value,
      children_count: childrenField.select.value,
      cesarean_count: cesareanField.select.value,
      blood_type: bloodField.select.value,
    };
  }

  /** @returns {boolean} */
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    for (const field of Object.values(textFields)) field.clearError();

    const lang = getLang();
    for (const { name, errorKey } of errors) {
      textFields[name].showError(ERRORS[errorKey]?.[lang] ?? errorKey);
    }

    if (errors.length > 0) {
      const first = textFields[errors[0].name];
      first.input.focus();
      requestAnimationFrame(() => {
        first.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
    }
    return errors.length === 0;
  }

  function isDirty() {
    return dirtyTracker.isDirty(getCurrentValues()) || phoneSection.isDirty();
  }

  /** @returns {Record<string, unknown>} */
  function getFormData() {
    const v = getCurrentValues();
    return {
      name: v.name.trim() ? toTitleCase(v.name) : null,
      city: v.city || null,
      age: v.age !== "" ? Number(v.age) : null,
      height: v.height !== "" ? Number(v.height) : null,
      weight: v.weight !== "" ? Number(v.weight) : null,
      children_count: v.children_count !== "" ? Number(v.children_count) : null,
      cesarean_count: v.cesarean_count !== "" ? Number(v.cesarean_count) : null,
      blood_type: v.blood_type || null,
      phones: phoneSection.getPayload(),
    };
  }

  /** @param {boolean} disabled */
  function setDisabled(disabled) {
    formBody.classList.toggle("form-disabled", disabled);
  }

  return {
    el: container,
    validate,
    isDirty,
    getFormData,
    setDisabled,
    destroy() {
      controller.abort();
      for (const c of components) c.destroy();
    },
  };
}
