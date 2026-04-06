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
        starSvg.setAttribute("width", "18");
        starSvg.setAttribute("height", "18");
        starSvg.setAttribute("viewBox", "0 0 256 256");
        starSvg.setAttribute("aria-hidden", "true");
        starSvg.setAttribute("fill", "#FFD60A");
        const starPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
        starPath.setAttribute("d", "M234.29,114.85l-45,38.83L203,211.75a16.4,16.4,0,0,1-24.5,17.82L128,198.49,77.47,229.57A16.4,16.4,0,0,1,53,211.75l13.76-58.07-45-38.83A16.46,16.46,0,0,1,31.08,86l59-4.76,22.76-55.08a16.36,16.36,0,0,1,30.27,0l22.75,55.08,59,4.76a16.46,16.46,0,0,1,9.37,28.86Z");
        starSvg.appendChild(starPath);
        badgesContainer.appendChild(starSvg);
      }
      if (phone.has_telegram) {
        const tSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        tSvg.setAttribute("width", "18");
        tSvg.setAttribute("height", "18");
        tSvg.setAttribute("viewBox", "0 0 256 256");
        tSvg.setAttribute("fill", "#2AABEE");
        const tPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
        tPath.setAttribute("d", "M228.88,26.19a9,9,0,0,0-9.16-1.57L17.06,103.93a14.22,14.22,0,0,0,2.43,27.21L72,141.45V200a15.92,15.92,0,0,0,10,14.83,15.91,15.91,0,0,0,17.51-3.73l25.32-26.26L165,220a15.88,15.88,0,0,0,10.51,4,16.3,16.3,0,0,0,5-.79,15.85,15.85,0,0,0,10.67-11.63L231.77,35A9,9,0,0,0,228.88,26.19ZM175.53,208,92.85,135.5l119-85.29Z");
        tSvg.appendChild(tPath);
        badgesContainer.appendChild(tSvg);
      }
      if (phone.has_whatsapp) {
        const wSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        wSvg.setAttribute("width", "18");
        wSvg.setAttribute("height", "18");
        wSvg.setAttribute("viewBox", "0 0 24 24");
        wSvg.setAttribute("fill", "#25D366");
        const wPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
        wPath.setAttribute("d", "M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z");
        wSvg.appendChild(wPath);
        badgesContainer.appendChild(wSvg);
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
        const fieldLabel = LABELS[input.name]?.[getLang()] ?? input.name;
        section1.showError(`${fieldLabel}: ${ERRORS[errorKey]?.[getLang()] ?? errorKey}`);
      } else {
        section1.clearError();
      }
    },
    { signal: controller.signal },
  );

  // Clear section error on input + filter input characters
  container.addEventListener(
    "input",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      if (!textFields[input.name]) return;

      // Filter: numeric fields — digits only
      if (input.name === "age" || input.name === "height" || input.name === "weight") {
        const cleaned = input.value.replace(/[^\d.]/g, "");
        if (cleaned !== input.value) input.value = cleaned;
      }

      // Filter: name — letters and spaces only
      if (input.name === "name") {
        const cleaned = input.value.replace(/[^a-zA-Zа-яёА-ЯЁ\s]/g, "");
        if (cleaned !== input.value) input.value = cleaned;
      }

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
