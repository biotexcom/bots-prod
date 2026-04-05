// @ts-check
import { COUNTRY_CODES, getLang, PHONE_ERRORS, t } from "../../i18n.js";
import { validatePhoneNumber, validateUsername } from "../../phone-validation.js";
import { el } from "../../utils/dom.js";
import { assemblePhone, findCountry, formatPhone, stripDialCode } from "../../utils/phone.js";
import { createToggleRow } from "./toggle-row.js";

/** @typedef {import("./phone-list.js").PhoneData} PhoneData */
/** @typedef {import("../../phone-manager.js").PhonePayload} PhonePayload */

/**
 * @typedef {{
 *   onSave?: (data: PhoneData) => void,
 *   onStar?: (data: PhoneData) => void,
 *   onDelete?: (id: number) => void,
 *   onAdd?: (data: PhonePayload) => void,
 *   onClose?: () => void,
 * }} SheetCallbacks
 */

/**
 * @param {{ phone?: PhoneData, mode: "edit" | "add", canDelete?: boolean, canMakePrimary?: boolean }} opts
 * @param {SheetCallbacks} [callbacks]
 * @returns {{ el: HTMLElement, overlay: HTMLElement, open: () => void, destroy: () => void }}
 */
export function createPhoneSheet(opts, callbacks = {}) {
  const controller = new AbortController();
  const { phone, mode } = opts;
  const isEdit = mode === "edit";

  const overlay = el("div", "sheet-overlay");
  const sheet = el("div", "sheet");
  sheet.appendChild(el("div", "sheet-handle"));

  // Title: flag + formatted number (edit) or "New number" (add)
  const title = el("div", "sheet-title");
  if (isEdit && phone) {
    const c = findCountry(phone.country_code);
    title.textContent = `${c.flag} ${formatPhone(phone.phone)}`;
  } else {
    title.textContent = t("Новый номер", "Yangi raqam");
  }
  sheet.appendChild(title);

  // Country code select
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

  // Phone number input
  const numberField = el("div", "sheet-field");
  numberField.appendChild(el("span", "sheet-field-label", t("Номер", "Raqam")));
  const numberInput = /** @type {HTMLInputElement} */ (document.createElement("input"));
  numberInput.className = "sheet-input";
  numberInput.inputMode = "numeric";
  numberInput.enterKeyHint = "next";
  numberInput.placeholder = t("Введите номер", "Raqamni kiriting");
  numberInput.setAttribute("aria-describedby", "phone-number-error");
  if (isEdit && phone) {
    numberInput.value = stripDialCode(phone.phone, phone.country_code);
  }
  numberField.appendChild(numberInput);
  sheet.appendChild(numberField);

  const numberError = el("div", "sheet-error");
  numberError.id = "phone-number-error";
  numberError.hidden = true;
  numberError.setAttribute("role", "alert");
  sheet.appendChild(numberError);

  // Strip non-digits as user types
  numberInput.addEventListener(
    "input",
    () => {
      const clean = numberInput.value.replace(/\D/g, "");
      if (clean !== numberInput.value) numberInput.value = clean;
      if (!numberError.hidden) clearErrors();
    },
    { signal: controller.signal },
  );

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
  usernameInput.enterKeyHint = "done";
  usernameInput.autocomplete = "off";
  usernameInput.setAttribute("aria-describedby", "phone-username-error");
  usernameInput.value = phone?.telegram_username ?? "";
  usernameField.appendChild(usernameInput);
  usernameRow.appendChild(usernameField);
  sheet.appendChild(usernameRow);

  const usernameError = el("div", "sheet-error");
  usernameError.id = "phone-username-error";
  usernameError.hidden = true;
  usernameError.setAttribute("role", "alert");
  sheet.appendChild(usernameError);

  // Strip invalid chars from username
  usernameInput.addEventListener(
    "input",
    () => {
      const clean = usernameInput.value.replace(/[^a-zA-Z0-9_]/g, "");
      if (clean !== usernameInput.value) usernameInput.value = clean;
      if (!usernameError.hidden) clearErrors();
    },
    { signal: controller.signal },
  );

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

  // --- Value reading + validation ---

  function clearErrors() {
    numberError.hidden = true;
    numberError.textContent = "";
    usernameError.hidden = true;
    usernameError.textContent = "";
  }

  /** @returns {PhonePayload} */
  function getValue() {
    const code = countrySelect.value;
    const digits = numberInput.value.replace(/\D/g, "");
    return {
      phone: assemblePhone(code, digits),
      country_code: code,
      is_primary: phone?.is_primary ?? false,
      has_telegram: tgRow.isChecked(),
      telegram_username: tgRow.isChecked() ? usernameInput.value.trim() || null : null,
      has_whatsapp: waRow.isChecked(),
    };
  }

  /** @returns {boolean} */
  function validateCurrent() {
    clearErrors();
    const lang = getLang();
    const digits = numberInput.value.replace(/\D/g, "");

    const phoneErr = validatePhoneNumber(digits, countrySelect.value);
    if (phoneErr) {
      numberError.textContent = PHONE_ERRORS[phoneErr]?.[lang] ?? phoneErr;
      numberError.hidden = false;
      numberInput.focus();
      return false;
    }

    if (tgRow.isChecked() && usernameInput.value.trim()) {
      const userErr = validateUsername(usernameInput.value.trim());
      if (userErr) {
        usernameError.textContent = PHONE_ERRORS[userErr]?.[lang] ?? userErr;
        usernameError.hidden = false;
        usernameInput.focus();
        return false;
      }
    }
    return true;
  }

  // --- Action buttons ---
  const actions = el("div", "sheet-actions");
  if (isEdit && phone) {
    if (opts.canMakePrimary !== false) {
      const starBtn = el(
        "button",
        "sheet-btn sheet-btn-primary",
        t("⭐ Сделать основным", "⭐ Asosiy qilish"),
      );
      starBtn.addEventListener(
        "click",
        () => {
          if (!validateCurrent()) return;
          callbacks.onStar?.({ ...getValue(), id: phone.id, is_primary: true });
          doClose();
        },
        { signal: controller.signal },
      );
      actions.appendChild(starBtn);
    }
    if (opts.canDelete !== false) {
      const deleteBtn = el("button", "sheet-btn sheet-btn-danger", t("Удалить", "O'chirish"));
      deleteBtn.addEventListener(
        "click",
        () => {
          callbacks.onDelete?.(phone.id);
          doClose();
        },
        { signal: controller.signal },
      );
      actions.appendChild(deleteBtn);
    }
  } else {
    const cancelBtn = el("button", "sheet-btn sheet-btn-cancel", t("Отмена", "Bekor qilish"));
    const addBtn = el("button", "sheet-btn sheet-btn-primary", t("Добавить", "Qo'shish"));
    cancelBtn.addEventListener("click", () => doClose(), { signal: controller.signal });
    addBtn.addEventListener(
      "click",
      () => {
        if (!validateCurrent()) return;
        callbacks.onAdd?.(getValue());
        doClose();
      },
      { signal: controller.signal },
    );
    actions.append(cancelBtn, addBtn);
  }
  sheet.appendChild(actions);

  // --- Close handling ---
  overlay.addEventListener(
    "click",
    () => {
      if (isEdit && phone) {
        if (!validateCurrent()) return;
        callbacks.onSave?.({ ...getValue(), id: phone.id });
      }
      doClose();
    },
    { signal: controller.signal },
  );

  function doClose() {
    overlay.classList.remove("active");
    sheet.classList.remove("active");
    callbacks.onClose?.();
  }

  function open() {
    overlay.classList.add("active");
    sheet.classList.add("active");
    if (!isEdit) requestAnimationFrame(() => numberInput.focus());
  }

  return { el: sheet, overlay, open, destroy: () => controller.abort() };
}
