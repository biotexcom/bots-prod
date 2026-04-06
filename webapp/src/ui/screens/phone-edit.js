// @ts-check
import { COUNTRY_CODES, getLang, PHONE_ERRORS, t } from "../../i18n.js";
import { validatePhoneNumber, validateUsername } from "../../phone-validation.js";
import { applyPhoneMask, assemblePhone, findCountry, stripDialCode } from "../../utils/phone.js";
import { createCell } from "../components/ios-cell.js";
import { createInputCell } from "../components/ios-input-cell.js";
import { createNavbar } from "../components/ios-navbar.js";
import { pushPicker } from "../components/ios-picker.js";
import { createSection } from "../components/ios-section.js";
import { createToggle } from "../components/ios-toggle.js";

/**
 * @typedef {{ id: number, phone: string, country_code: string, is_primary: boolean, has_telegram: boolean, telegram_username: string | null, has_whatsapp: boolean }} PhoneData
 */

const tg = globalThis.Telegram?.WebApp;

/**
 * Push a phone edit/add screen onto the nav stack.
 * @param {import("../../nav.js").NavStack} nav
 * @param {{ phone?: PhoneData, mode: "edit" | "add", canDelete?: boolean, canMakePrimary?: boolean, onSave: (data: object) => void, onDelete?: (id: number) => void, onAdd?: (data: object) => void }} options
 */
export function pushPhoneEdit(nav, options) {
  nav.push("phone-edit", (screenEl) => {
    const { phone, mode, canDelete = false, canMakePrimary = false } = options;
    const lang = getLang();

    /** @type {Array<{ destroy: () => void }>} */
    const components = [];

    let currentCountry = phone?.country_code ?? "UZ";

    // --- Navbar ---
    const title =
      mode === "edit" ? t("Редактировать", "Tahrirlash") : t("Новый телефон", "Yangi telefon");
    const navbar = createNavbar({
      title,
      leftText: t("Отмена", "Bekor"),
      rightText: t("Готово", "Tayyor"),
      onLeft: () => nav.pop(),
      onRight: onDone,
    });
    components.push(navbar);
    screenEl.appendChild(navbar.el);

    // --- Scroll container ---
    const scroll = document.createElement("div");
    scroll.className = "scroll-container";

    // --- Section: Country + Phone ---
    const phoneSection = createSection(t("Номер телефона", "Telefon raqami"));
    components.push(phoneSection);

    const country = findCountry(currentCountry);
    const countryCell = createCell({
      label: t("Страна", "Davlat"),
      value: `${country.name[lang]} (${country.dial})`,
      chevron: true,
      onClick: openCountryPicker,
    });
    // Add circle flag image before value
    const flagImg = document.createElement("img");
    flagImg.src = `assets/flags/${currentCountry.toLowerCase()}.svg`;
    flagImg.width = 20;
    flagImg.height = 20;
    flagImg.style.cssText = "border-radius:50%;margin-left:8px;flex-shrink:0";
    const valueEl = countryCell.el.querySelector(".ios-cell__value");
    if (valueEl) countryCell.el.insertBefore(flagImg, valueEl);
    components.push(countryCell);

    const initialDigits = phone ? stripDialCode(phone.phone, phone.country_code) : "";
    const phoneInput = createInputCell({
      label: t("Номер", "Raqam"),
      name: "phone",
      value: initialDigits,
      placeholder: t("обязательно", "majburiy"),
      inputmode: "tel",
      enterkeyhint: "done",
    });
    components.push(phoneInput);

    // Auto-format phone digits with mask (90 123-45-67)
    phoneInput.input.addEventListener("input", () => {
      const raw = phoneInput.input.value.replace(/\D/g, "");
      const formatted = applyPhoneMask(raw, currentCountry);
      if (formatted !== phoneInput.input.value) {
        phoneInput.input.value = formatted;
      }
    });

    // Format initial value if editing
    if (initialDigits) {
      phoneInput.input.value = applyPhoneMask(initialDigits, currentCountry);
    }

    phoneSection.section.appendChild(countryCell.el);
    phoneSection.section.appendChild(phoneInput.el);

    // --- Section: Messaging ---
    const messagingSection = createSection(t("Мессенджеры", "Messenjerlar"));
    components.push(messagingSection);

    const telegramToggle = createToggle({
      label: "Telegram",
      checked: phone?.has_telegram ?? false,
      onChange: onTelegramToggle,
    });
    components.push(telegramToggle);

    // Username: full-width input with @ prefix
    const usernameCell = document.createElement("div");
    usernameCell.className = "ios-cell ios-cell--input";
    const atPrefix = document.createElement("span");
    atPrefix.textContent = "@";
    atPrefix.style.cssText = "color:var(--ios-text-primary);flex-shrink:0";
    const usernameField = document.createElement("input");
    usernameField.className = "ios-cell__input";
    usernameField.name = "username";
    usernameField.type = "text";
    usernameField.placeholder = t("имя_пользователя", "foydalanuvchi_nomi");
    usernameField.setAttribute("enterkeyhint", "done");
    usernameField.setAttribute("autocapitalize", "off");
    usernameField.setAttribute("autocorrect", "off");
    usernameField.style.marginLeft = "0";
    if (phone?.telegram_username) usernameField.value = phone.telegram_username;
    usernameCell.appendChild(atPrefix);
    usernameCell.appendChild(usernameField);
    const usernameInput = { el: usernameCell, input: usernameField, destroy() {} };
    components.push(usernameInput);

    // Hide username initially if Telegram is off
    if (!telegramToggle.isChecked()) {
      usernameInput.el.style.display = "none";
    }

    const whatsappToggle = createToggle({
      label: "WhatsApp",
      checked: phone?.has_whatsapp ?? false,
    });
    components.push(whatsappToggle);

    messagingSection.section.appendChild(telegramToggle.el);
    messagingSection.section.appendChild(usernameInput.el);
    messagingSection.section.appendChild(whatsappToggle.el);

    // --- Action buttons (edit mode only, always visible, disabled by state) ---
    /** @type {HTMLElement | null} */
    let primarySection = null;
    /** @type {HTMLElement | null} */
    let deleteSection = null;

    if (mode === "edit") {
      // "Make Primary" button — disabled when already primary
      const primaryBtn = document.createElement("div");
      primaryBtn.className = "ios-section";
      const primaryCell = createCell({
        label: t("Сделать основным", "Asosiy qilish"),
        variant: "centered",
        onClick: canMakePrimary ? onMakePrimary : undefined,
      });
      primaryCell.el.querySelector(".ios-cell__label")?.classList.add("ios-cell__label--tint");
      if (!canMakePrimary) {
        primaryCell.el.style.opacity = "0.3";
        primaryCell.el.style.pointerEvents = "none";
      }
      components.push(primaryCell);
      primaryBtn.appendChild(primaryCell.el);
      primarySection = primaryBtn;

      // "Delete" button — disabled when primary OR only phone
      const deleteBtn = document.createElement("div");
      deleteBtn.className = "ios-section";
      const deleteCell = createCell({
        label: t("Удалить телефон", "Telefonni o'chirish"),
        variant: "centered",
        onClick: canDelete ? onDeletePhone : undefined,
      });
      deleteCell.el.querySelector(".ios-cell__label")?.classList.add("ios-cell__label--destructive");
      if (!canDelete) {
        deleteCell.el.style.opacity = "0.3";
        deleteCell.el.style.pointerEvents = "none";
      }
      components.push(deleteCell);
      deleteBtn.appendChild(deleteCell.el);
      deleteSection = deleteBtn;
    }

    // Assemble
    phoneSection.appendTo(scroll);
    messagingSection.appendTo(scroll);
    if (primarySection) scroll.appendChild(primarySection);
    if (deleteSection) scroll.appendChild(deleteSection);
    screenEl.appendChild(scroll);

    // --- Blur validation on phone input ---
    phoneInput.input.addEventListener("focusout", () => {
      const digits = phoneInput.input.value.replace(/\D/g, "");
      if (!digits) {
        phoneSection.clearError();
        return;
      }
      const phoneError = validatePhoneNumber(digits, currentCountry);
      if (phoneError) {
        phoneSection.showError(PHONE_ERRORS[phoneError]?.[lang] ?? phoneError);
      } else {
        phoneSection.clearError();
      }
    });

    // --- Handlers ---

    /** @param {boolean} checked */
    function onTelegramToggle(checked) {
      usernameInput.el.style.display = checked ? "" : "none";
      if (!checked) {
        usernameInput.input.value = "";
        messagingSection.clearError();
      }
    }

    function openCountryPicker() {
      pushPicker(nav, {
        title: t("Страна", "Davlat"),
        items: COUNTRY_CODES.map((c) => ({
          value: c.code,
          label: `${c.name[lang]} (${c.dial})`,
          icon: `assets/flags/${c.code.toLowerCase()}.svg`,
        })),
        selected: currentCountry,
        onSelect(value) {
          currentCountry = value;
          const c = findCountry(value);
          countryCell.setValue(`${c.name[lang]} (${c.dial})`);
          flagImg.src = `assets/flags/${value.toLowerCase()}.svg`;
          // Re-format existing digits with new country mask
          const raw = phoneInput.input.value.replace(/\D/g, "");
          if (raw) phoneInput.input.value = applyPhoneMask(raw, value);
        },
      });
    }

    function onDone() {
      // Validate phone number (strip formatting)
      const digits = phoneInput.input.value.replace(/\D/g, "");
      const phoneError = validatePhoneNumber(digits, currentCountry);
      if (phoneError) {
        phoneSection.showError(PHONE_ERRORS[phoneError]?.[lang] ?? phoneError);
        phoneInput.input.focus();
        tg?.HapticFeedback?.notificationOccurred("error");
        return;
      }
      phoneSection.clearError();

      // Validate username if Telegram is on
      if (telegramToggle.isChecked() && usernameInput.input.value.trim()) {
        const usernameError = validateUsername(usernameInput.input.value.trim());
        if (usernameError) {
          messagingSection.showError(PHONE_ERRORS[usernameError]?.[lang] ?? usernameError);
          usernameInput.input.focus();
          tg?.HapticFeedback?.notificationOccurred("error");
          return;
        }
      }
      messagingSection.clearError();

      const fullPhone = assemblePhone(currentCountry, digits);
      const payload = {
        id: phone?.id,
        phone: fullPhone,
        country_code: currentCountry,
        is_primary: phone?.is_primary ?? false,
        has_telegram: telegramToggle.isChecked(),
        telegram_username: telegramToggle.isChecked()
          ? usernameInput.input.value.trim() || null
          : null,
        has_whatsapp: whatsappToggle.isChecked(),
      };

      if (mode === "edit") {
        options.onSave(payload);
      } else {
        options.onAdd?.(payload);
      }
      nav.pop();
    }

    function onDeletePhone() {
      const msg = t("Удалить телефон?", "Telefonni o'chirishmi?");
      if (tg?.isVersionAtLeast?.("6.2")) {
        tg.showConfirm(msg, (confirmed) => {
          if (!confirmed) return;
          tg.HapticFeedback?.impactOccurred("heavy");
          options.onDelete?.(/** @type {number} */ (phone?.id));
          nav.pop();
        });
      } else {
        // Fallback for localhost / old SDK
        if (globalThis.confirm?.(msg) ?? true) {
          options.onDelete?.(/** @type {number} */ (phone?.id));
          nav.pop();
        }
      }
    }

    function onMakePrimary() {
      const digits =
        phoneInput.input.value.replace(/\D/g, "") ||
        stripDialCode(/** @type {string} */ (phone?.phone), currentCountry);
      const fullPhone = assemblePhone(currentCountry, digits);
      options.onSave({
        id: phone?.id,
        phone: fullPhone,
        country_code: currentCountry,
        is_primary: true,
        has_telegram: telegramToggle.isChecked(),
        telegram_username: telegramToggle.isChecked()
          ? usernameInput.input.value.trim() || null
          : null,
        has_whatsapp: whatsappToggle.isChecked(),
      });
      nav.pop();
    }

    return {
      destroy() {
        for (const c of components) c.destroy();
      },
    };
  });
}
