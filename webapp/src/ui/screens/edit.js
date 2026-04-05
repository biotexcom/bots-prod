// @ts-check
import { createDirtyTracker } from "../../form-tracker.js";
import {
  BLOOD_TYPE_DISPLAY_UZ,
  BLOOD_TYPES,
  CITIES_RU,
  CITIES_UZ,
  ERRORS,
  getLang,
  LABELS,
  t,
} from "../../i18n.js";
import { createPhoneManager } from "../../phone-manager.js";
import { findCountry, formatPhone } from "../../utils/phone.js";
import { toTitleCase, validateAll, validateField } from "../../validation.js";
import { createCell } from "../components/ios-cell.js";
import { createInputCell } from "../components/ios-input-cell.js";
import { pushPicker } from "../components/ios-picker.js";
import { createSection } from "../components/ios-section.js";
import { createIcon } from "../icons.js";

/**
 * @typedef {import("../../phone-manager.js").PhonePayload} PhonePayload
 * @typedef {{ id: number, phone: string, country_code: string, is_primary: boolean, has_telegram: boolean, telegram_username: string | null, has_whatsapp: boolean }} PhoneData
 */

/**
 * @param {string | null} value
 * @returns {string}
 */
function displayCity(value) {
  if (!value) return "";
  const lang = getLang();
  if (lang === "uz") {
    const idx = CITIES_RU.indexOf(value);
    return idx >= 0 ? CITIES_UZ[idx] : value;
  }
  return value;
}

/**
 * @param {string | null} value
 * @returns {string}
 */
function displayBloodType(value) {
  if (!value) return "";
  const lang = getLang();
  return lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[value] ?? value) : value;
}

/**
 * Create the edit form screen (iOS style).
 * @param {{ name: string | null, city: string | null, age: number | null, height: number | null, weight: number | null, children_count: number | null, cesarean_count: number | null, blood_type: string | null, phones: PhoneData[] }} data
 * @param {{ nav: import("../../nav.js").NavStack, onPhoneTap?: (phone: PhoneData) => void, onPhoneAdd?: () => void, onSave?: () => void }} options
 * @returns {{ el: HTMLElement, validate: () => boolean, isDirty: () => boolean, getFormData: () => Record<string, unknown>, setDisabled: (disabled: boolean) => void, phoneManager: ReturnType<typeof createPhoneManager>, rerenderPhones: () => void, destroy: () => void }}
 */
export function createEditScreen(data, options) {
  const { nav, onPhoneTap, onPhoneAdd, onSave } = options;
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
  navTitle.textContent = t("Редактирование", "Tahrirlash");
  const saveBtn = document.createElement("button");
  saveBtn.className = "ios-navbar__btn ios-navbar__btn--right";
  saveBtn.type = "button";
  saveBtn.textContent = t("Сохранить", "Saqlash");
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
    inputmode: "decimal",
    enterkeyhint: "done",
  });

  for (const cell of [nameCell, ageCell, heightCell, weightCell]) {
    components.push(cell);
    section1.section.appendChild(cell.el);
  }

  /** @type {Record<string, ReturnType<typeof createInputCell>>} */
  const textFields = { name: nameCell, age: ageCell, height: heightCell, weight: weightCell };

  // --- Section 2: Details (pickers) ---
  const section2 = createSection(t("Подробности", "Batafsil"));
  components.push(section2);

  function openCityPicker() {
    const lang = getLang();
    const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
    pushPicker(nav, {
      title: LABELS.city[lang],
      items: CITIES_RU.map((val, i) => ({ value: val, label: labels[i] })),
      selected: currentValues.city,
      onSelect(value) {
        currentValues.city = value;
        cityCell.setValue(lang === "uz" ? CITIES_UZ[CITIES_RU.indexOf(value)] : value);
      },
    });
  }

  function openBloodPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.blood_type[lang],
      items: BLOOD_TYPES.map((val) => ({
        value: val,
        label: lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val,
      })),
      selected: currentValues.blood_type,
      onSelect(value) {
        currentValues.blood_type = value;
        bloodCell.setValue(lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[value] ?? value) : value);
      },
    });
  }

  function openChildrenPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.children_count[lang],
      items: Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) })),
      selected: currentValues.children_count,
      onSelect(value) {
        currentValues.children_count = value;
        childrenCell.setValue(value);
      },
    });
  }

  function openCesareanPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.cesarean_count[lang],
      items: Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) })),
      selected: currentValues.cesarean_count,
      onSelect(value) {
        currentValues.cesarean_count = value;
        cesareanCell.setValue(value);
      },
    });
  }

  const cityCell = createCell({
    label: LABELS.city[lang],
    value: displayCity(data.city),
    icon: createIcon("city"),
    chevron: true,
    onClick: openCityPicker,
  });
  const bloodCell = createCell({
    label: LABELS.blood_type[lang],
    value: displayBloodType(data.blood_type),
    icon: createIcon("blood_type"),
    chevron: true,
    onClick: openBloodPicker,
  });
  const childrenCell = createCell({
    label: LABELS.children_count[lang],
    value: data.children_count != null ? String(data.children_count) : "",
    icon: createIcon("children_count"),
    chevron: true,
    onClick: openChildrenPicker,
  });
  const cesareanCell = createCell({
    label: LABELS.cesarean_count[lang],
    value: data.cesarean_count != null ? String(data.cesarean_count) : "",
    icon: createIcon("cesarean_count"),
    chevron: true,
    onClick: openCesareanPicker,
  });

  for (const cell of [cityCell, bloodCell, childrenCell, cesareanCell]) {
    components.push(cell);
    section2.section.appendChild(cell.el);
  }

  // --- Section 3: Phones ---
  const section3 = createSection(t("Телефоны", "Telefonlar"));
  components.push(section3);

  const phoneManager = createPhoneManager(data.phones);
  /** @type {Array<{ destroy: () => void }>} */
  let phoneCells = [];

  // Phone footer row: "2 из 5" left + "Добавить телефон" right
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
  addPhoneLink.addEventListener("click", () => onPhoneAdd?.(), { signal: controller.signal });

  phoneFooterRow.appendChild(phoneCount);
  phoneFooterRow.appendChild(addPhoneLink);

  function rerenderPhones() {
    for (const c of phoneCells) c.destroy();
    phoneCells = [];
    section3.section.textContent = "";

    const phones = phoneManager.getPhones();
    const fragment = document.createDocumentFragment();

    for (const phone of phones) {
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
      const badgesContainer = document.createElement("span");
      badgesContainer.className = "ios-badges";
      if (phone.is_primary) {
        const starSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        starSvg.setAttribute("width", "16");
        starSvg.setAttribute("height", "16");
        starSvg.setAttribute("viewBox", "0 0 256 256");
        starSvg.setAttribute("aria-hidden", "true");
        starSvg.setAttribute("fill", "none");
        starSvg.setAttribute("stroke", "#FFD60A");
        starSvg.setAttribute("stroke-width", "16");
        starSvg.setAttribute("stroke-linecap", "round");
        starSvg.setAttribute("stroke-linejoin", "round");
        const starPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
        starPath.setAttribute("d", "M128,189.09l54.72,33.65a8.4,8.4,0,0,0,12.52-9.17l-14.88-62.79,48.7-42A8.46,8.46,0,0,0,224.27,94L160.36,88.8,135.74,29.2a8.36,8.36,0,0,0-15.48,0L95.64,88.8,31.73,94a8.46,8.46,0,0,0-4.79,14.83l48.7,42L60.76,213.57a8.4,8.4,0,0,0,12.52,9.17Z");
        starSvg.appendChild(starPath);
        badgesContainer.appendChild(starSvg);
      }
      if (phone.has_telegram) {
        const tb = document.createElement("span");
        tb.className = "ios-badge ios-badge--telegram";
        tb.textContent = "T";
        badgesContainer.appendChild(tb);
      }
      if (phone.has_whatsapp) {
        const wb = document.createElement("span");
        wb.className = "ios-badge ios-badge--whatsapp";
        wb.textContent = "W";
        badgesContainer.appendChild(wb);
      }
      if (badgesContainer.children.length > 0) {
        // Insert before chevron (last child)
        const chevron = row.el.querySelector(".ios-cell__chevron");
        if (chevron) {
          row.el.insertBefore(badgesContainer, chevron);
        } else {
          row.el.appendChild(badgesContainer);
        }
      }

      phoneCells.push(row);
      fragment.appendChild(row.el);
    }

    section3.section.appendChild(fragment);

    // Footer row: count + add link
    addPhoneLink.style.display = phoneManager.canAdd() ? "" : "none";
    const total = phones.length;
    phoneCount.textContent = total > 0 ? `${total} ${t("из", "ta")} 5` : "";
  }

  rerenderPhones();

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

  // --- iOS keyboard scroll: ensure focused input is visible ---
  const fieldOrder = ["name", "age", "height", "weight"];
  container.addEventListener(
    "focusin",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      if (!textFields[input.name]) return;
      setTimeout(() => {
        input.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 300);
    },
    { signal: controller.signal },
  );

  // --- enterkeyhint "next": move focus to next input ---
  container.addEventListener(
    "keydown",
    (e) => {
      if (e.key !== "Enter") return;
      const input = /** @type {HTMLInputElement} */ (e.target);
      const idx = fieldOrder.indexOf(input.name);
      if (idx === -1 || idx >= fieldOrder.length - 1) return;
      e.preventDefault();
      textFields[fieldOrder[idx + 1]].input.focus();
    },
    { signal: controller.signal },
  );

  // --- Validation on blur (delegated) ---
  container.addEventListener(
    "focusout",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field) return;
      const errorKey = validateField(input.name, input.value);
      if (errorKey) {
        section1.showError(ERRORS[errorKey]?.[getLang()] ?? errorKey);
      } else {
        section1.clearError();
      }
    },
    { signal: controller.signal },
  );

  // Clear section error on input
  container.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      if (!textFields[input.name]) return;
      if (!validateField(input.name, input.value)) {
        section1.clearError();
      }
    },
    { signal: controller.signal },
  );

  // --- Public API ---
  /** @returns {boolean} */
  function validate() {
    /** @type {Record<string, string>} */
    const values = {};
    for (const [name, field] of Object.entries(textFields)) {
      values[name] = field.input.value;
    }
    const errors = validateAll(values);
    section1.clearError();

    if (errors.length > 0) {
      const lang = getLang();
      section1.showError(ERRORS[errors[0].errorKey]?.[lang] ?? errors[0].errorKey);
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
    destroy() {
      controller.abort();
      for (const c of phoneCells) c.destroy();
      for (const c of components) c.destroy();
    },
  };
}
