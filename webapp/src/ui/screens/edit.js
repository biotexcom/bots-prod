// @ts-check
import { createDirtyTracker } from "../../form-tracker.js";
import { ERRORS, getLang, LABELS, t } from "../../i18n.js";
import { toTitleCase, validateAll } from "../../validation.js";
import { createCell } from "../components/ios-cell.js";
import { createInputCell } from "../components/ios-input-cell.js";
import { createSection } from "../components/ios-section.js";
import { createIcon } from "../icons.js";
import { wireFormEvents } from "./edit-events.js";
import { createPhoneSection } from "./edit-phones.js";
import { createPickerOpeners, displayBloodType, displayCity } from "./edit-pickers.js";

/**
 * @typedef {import("./edit-phones.js").PhoneData} PhoneData
 */

/**
 * Create the edit form screen (iOS style).
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @param {{ nav: import("../../nav.js").NavStack, mode?: "edit" | "create", onPhoneTap?: (phone: PhoneData) => void | Promise<void>, onPhoneAdd?: () => void | Promise<void>, onSave?: () => void }} options
 * @returns {{ el: HTMLElement, validate: () => boolean, isDirty: () => boolean, getFormData: () => Record<string, unknown>, setDisabled: (disabled: boolean) => void, phoneManager: ReturnType<typeof import("../../phone-manager.js").createPhoneManager>, rerenderPhones: () => void, saveBtn: HTMLButtonElement, destroy: () => void }}
 */
export function createEditScreen(data, options) {
  const { nav, mode = "edit", onPhoneTap, onPhoneAdd, onSave } = options;
  const isCreate = mode === "create";
  /** @type {Array<{ destroy: () => void }>} */
  const components = [];
  const controller = new AbortController();

  // Outer wrapper: navbar + scrollable form
  const wrapper = document.createElement("div");
  wrapper.style.cssText = "display:flex;flex-direction:column;height:100%";

  // Navbar: "Edit Contact" + Save
  const navbar = document.createElement("div");
  navbar.className = "ios-navbar";
  const navSpacer = document.createElement("span");
  navSpacer.className = "ios-navbar__btn ios-navbar__btn--left";
  const navTitle = document.createElement("span");
  navTitle.className = "ios-navbar__title";
  navTitle.textContent = isCreate
    ? t("Добавить анкету", "Anketa qo'shish")
    : t("Редактирование", "Tahrirlash");
  const saveBtn = document.createElement("button");
  saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
  saveBtn.type = "button";
  saveBtn.textContent = isCreate ? t("Добавить", "Qo'shish") : t("Сохранить", "Saqlash");
  saveBtn.disabled = true;
  saveBtn.addEventListener("click", () => onSave?.(), { signal: controller.signal });
  navbar.append(navSpacer, navTitle, saveBtn);
  wrapper.appendChild(navbar);

  const container = document.createElement("div");
  container.className = "scroll-container";
  wrapper.appendChild(container);

  const lang = getLang();

  // --- Mutable state for picker fields ---
  const currentValues = {
    city: data.city ?? "",
    blood_type: data.blood_type ?? "",
    children_count: data.children_count != null ? String(data.children_count) : "",
    cesarean_count: data.cesarean_count != null ? String(data.cesarean_count) : "",
  };

  // --- Section 1: Personal Info ---
  const section1 = createSection(t("Личные данные", "Shaxsiy ma'lumotlar"));
  components.push(section1);

  const optional = t("необязательно", "ixtiyoriy");

  const nameCell = createInputCell({
    label: LABELS.name[lang],
    name: "name",
    value: data.name,
    placeholder: optional,
    enterkeyhint: "next",
    autocomplete: "name",
  });
  const ageCell = createInputCell({
    label: LABELS.age[lang],
    name: "age",
    value: data.age,
    placeholder: optional,
    inputmode: "numeric",
    enterkeyhint: "next",
  });
  const heightCell = createInputCell({
    label: LABELS.height[lang],
    name: "height",
    value: data.height,
    placeholder: optional,
    inputmode: "numeric",
    enterkeyhint: "next",
  });
  const weightCell = createInputCell({
    label: LABELS.weight[lang],
    name: "weight",
    value: data.weight,
    placeholder: optional,
    inputmode: "numeric",
    enterkeyhint: "done",
  });

  section1.error.id = "section1-error";
  for (const cell of [nameCell, ageCell, heightCell, weightCell]) {
    components.push(cell);
    cell.input.setAttribute("aria-describedby", "section1-error");
    section1.section.appendChild(cell.el);
  }

  /** @type {Record<string, ReturnType<typeof createInputCell>>} */
  const textFields = { name: nameCell, age: ageCell, height: heightCell, weight: weightCell };

  // --- Section 2: Details (pickers) ---
  const section2 = createSection(t("Подробности", "Batafsil"));
  components.push(section2);

  /** @type {{ openCityPicker: () => void, openBloodPicker: () => void, openChildrenPicker: () => void, openCesareanPicker: () => void }} */
  let pickerOpeners;

  const cityCell = createCell({
    label: LABELS.city[lang],
    value: displayCity(data.city),
    icon: createIcon("city"),
    chevron: true,
    onClick: () => pickerOpeners.openCityPicker(),
  });
  const bloodCell = createCell({
    label: LABELS.blood_type[lang],
    value: displayBloodType(data.blood_type),
    icon: createIcon("blood_type"),
    chevron: true,
    onClick: () => pickerOpeners.openBloodPicker(),
  });
  const childrenCell = createCell({
    label: LABELS.children_count[lang],
    value: data.children_count != null ? String(data.children_count) : "",
    icon: createIcon("children_count"),
    chevron: true,
    onClick: () => pickerOpeners.openChildrenPicker(),
  });
  const cesareanCell = createCell({
    label: LABELS.cesarean_count[lang],
    value: data.cesarean_count != null ? String(data.cesarean_count) : "",
    icon: createIcon("cesarean_count"),
    chevron: true,
    onClick: () => pickerOpeners.openCesareanPicker(),
  });

  pickerOpeners = createPickerOpeners(nav, currentValues, {
    cityCell,
    bloodCell,
    childrenCell,
    cesareanCell,
  });

  for (const cell of [cityCell, bloodCell, childrenCell, cesareanCell]) {
    components.push(cell);
    section2.section.appendChild(cell.el);
  }

  // --- Section 3: Phones ---
  const {
    section: section3,
    phoneManager,
    phoneFooterRow,
    rerenderPhones,
    destroyPhoneCells,
  } = createPhoneSection(data.phones, { onPhoneTap, onPhoneAdd }, controller.signal);
  components.push(section3);

  // Assemble sections
  section1.appendTo(container);
  section2.appendTo(container);
  section3.appendTo(container);
  container.appendChild(phoneFooterRow);

  // --- Dirty tracking ---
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

  /** @returns {Record<string, string>} */
  function getCurrentValues() {
    return {
      name: nameCell.input.value,
      age: ageCell.input.value,
      height: heightCell.input.value,
      weight: weightCell.input.value,
      city: currentValues.city,
      blood_type: currentValues.blood_type,
      children_count: currentValues.children_count,
      cesarean_count: currentValues.cesarean_count,
    };
  }

  // --- Delegated keyboard/validation events ---
  wireFormEvents(container, textFields, section1, controller.signal);

  // --- Public API ---
  /** @returns {boolean} */
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    const lang = getLang();
    section1.clearError();
    section3.clearError();

    // Text field format errors (invalid name, out-of-range numbers)
    if (errors.length > 0) {
      section1.showError(ERRORS[errors[0].errorKey]?.[lang] ?? errors[0].errorKey);
      const first = textFields[errors[0].name];
      first.input.focus();
      requestAnimationFrame(() => {
        first.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    // Create mode: name is required
    if (isCreate && !nameCell.input.value.trim()) {
      section1.showError(ERRORS.name_required[lang]);
      nameCell.input.focus();
      requestAnimationFrame(() => {
        nameCell.input.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    // Create mode: at least one phone
    if (isCreate && phoneManager.getPhones().length === 0) {
      section3.showError(ERRORS.phone_required_create[lang]);
      globalThis.Telegram?.WebApp?.HapticFeedback?.notificationOccurred("error");
      return false;
    }

    return true;
  }

  function isDirty() {
    return dirtyTracker.isDirty(getCurrentValues()) || phoneManager.isDirty();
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
      phones: phoneManager.getPayload(),
    };
  }

  /** @param {boolean} disabled */
  function setDisabled(disabled) {
    container.classList.toggle("form-disabled", disabled);
  }

  return {
    el: wrapper,
    validate,
    isDirty,
    getFormData,
    setDisabled,
    phoneManager,
    rerenderPhones,
    saveBtn,
    destroy() {
      controller.abort();
      destroyPhoneCells();
      for (const c of components) c.destroy();
    },
  };
}
