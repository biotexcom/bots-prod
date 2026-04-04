// @ts-check

import { COUNTRY_CODES, t } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * @typedef {import("./phone-list.js").PhoneData} PhoneData
 */

/**
 * Create bottom sheet for phone editing/adding.
 * @param {{ phone?: PhoneData, mode: "edit" | "add" }} opts
 * @param {{ onClose?: () => void }} [callbacks]
 * @returns {{ el: HTMLElement, overlay: HTMLElement, open: () => void, close: () => void, destroy: () => void }}
 */
export function createPhoneSheet(opts, callbacks = {}) {
  const controller = new AbortController();
  const { phone, mode } = opts;
  const isEdit = mode === "edit";

  const overlay = el("div", "sheet-overlay");
  const sheet = el("div", "sheet");

  sheet.appendChild(el("div", "sheet-handle"));

  const title = el("div", "sheet-title");
  if (isEdit && phone) {
    title.textContent = phone.phone;
  } else {
    title.textContent = t("Новый номер", "Yangi raqam");
  }
  sheet.appendChild(title);

  // Country code field (native select)
  const countryField = el("div", "sheet-field");
  countryField.appendChild(el("span", "sheet-field-label", t("Код страны", "Mamlakat kodi")));
  const countrySelect = /** @type {HTMLSelectElement} */ (document.createElement("select"));
  countrySelect.className = "sheet-country-select";
  for (const c of COUNTRY_CODES) {
    const opt = document.createElement("option");
    opt.value = c.code;
    opt.textContent = `${c.flag} ${c.dial}`;
    if (c.code === (phone?.country_code ?? "UZ")) opt.selected = true;
    countrySelect.appendChild(opt);
  }
  countryField.appendChild(countrySelect);
  sheet.appendChild(countryField);

  // Phone number field — strip dial code for display
  const selectedCountry =
    COUNTRY_CODES.find((c) => c.code === (phone?.country_code ?? "UZ")) ?? COUNTRY_CODES[0];
  const numberField = el("div", "sheet-field");
  numberField.appendChild(el("span", "sheet-field-label", t("Номер", "Raqam")));
  const numberInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  numberInput.className = "sheet-input";
  numberInput.inputMode = "tel";
  numberInput.placeholder = t("Введите номер", "Raqamni kiriting");
  if (isEdit && phone) {
    const dial = selectedCountry.dial.replace("+", "");
    numberInput.value = phone.phone.replace(`+${dial}`, "").trim();
  }
  numberField.appendChild(numberInput);
  sheet.appendChild(numberField);

  // Telegram toggle
  const tgRow = createToggleRow(
    "phone-badge phone-badge-tg",
    "T",
    "Telegram",
    phone?.has_telegram ?? false,
    controller,
  );
  sheet.appendChild(tgRow.el);

  // Username row (hidden when Telegram OFF)
  const usernameRow = el("div", "username-row");
  usernameRow.hidden = !(phone?.has_telegram ?? false);
  const usernameField = el("div", "username-field");
  usernameField.appendChild(el("span", "username-prefix", "@"));
  const usernameInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  usernameInput.className = "username-input";
  usernameInput.placeholder = "username";
  usernameInput.value = phone?.telegram_username ?? "";
  usernameField.appendChild(usernameInput);
  usernameRow.appendChild(usernameField);
  sheet.appendChild(usernameRow);

  tgRow.onChange = (on) => {
    usernameRow.hidden = !on;
  };

  // WhatsApp toggle
  const waRow = createToggleRow(
    "phone-badge phone-badge-wa",
    "W",
    "WhatsApp",
    phone?.has_whatsapp ?? false,
    controller,
  );
  sheet.appendChild(waRow.el);

  // Action buttons
  const actions = el("div", "sheet-actions");
  if (isEdit) {
    const starBtn = el(
      "button",
      "sheet-btn sheet-btn-primary",
      t("⭐ Сделать основным", "⭐ Asosiy qilish"),
    );
    const deleteBtn = el("button", "sheet-btn sheet-btn-danger", t("Удалить", "O'chirish"));
    actions.append(starBtn, deleteBtn);
  } else {
    const cancelBtn = el("button", "sheet-btn sheet-btn-cancel", t("Отмена", "Bekor qilish"));
    const addBtn = el("button", "sheet-btn sheet-btn-primary", t("Добавить", "Qo'shish"));
    cancelBtn.addEventListener("click", () => close(), { signal: controller.signal });
    actions.append(cancelBtn, addBtn);
  }
  sheet.appendChild(actions);

  overlay.addEventListener("click", () => close(), { signal: controller.signal });

  function open() {
    overlay.classList.add("active");
    sheet.classList.add("active");
    if (!isEdit) {
      requestAnimationFrame(() => numberInput.focus());
    }
  }

  function close() {
    overlay.classList.remove("active");
    sheet.classList.remove("active");
    callbacks.onClose?.();
  }

  return { el: sheet, overlay, open, close, destroy: () => controller.abort() };
}

/**
 * @param {string} badgeClass
 * @param {string} badgeText
 * @param {string} label
 * @param {boolean} initial
 * @param {AbortController} controller
 * @returns {{ el: HTMLElement, onChange: ((on: boolean) => void) | null }}
 */
function createToggleRow(badgeClass, badgeText, label, initial, controller) {
  const row = el("div", "toggle-row");

  const icon = el("span", "toggle-icon");
  const badge = el("span", badgeClass, badgeText);
  badge.style.width = "28px";
  badge.style.height = "28px";
  badge.style.borderRadius = "7px";
  badge.style.fontSize = "13px";
  icon.appendChild(badge);
  row.appendChild(icon);

  row.appendChild(el("span", "toggle-label", label));

  const toggle = el("button", "toggle-switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(initial));
  const knob = el("span", "toggle-knob");
  toggle.appendChild(knob);
  row.appendChild(toggle);

  /** @type {((on: boolean) => void) | null} */
  let onChange = null;

  toggle.addEventListener(
    "click",
    () => {
      const on = toggle.getAttribute("aria-checked") === "true";
      toggle.setAttribute("aria-checked", String(!on));
      onChange?.(!on);
    },
    { signal: controller.signal },
  );

  return {
    el: row,
    set onChange(fn) {
      onChange = fn;
    },
    get onChange() {
      return onChange;
    },
  };
}
