// @ts-check
import { t } from "../../i18n.js";
import { createSection } from "../components/ios-section.js";
import { createToggle } from "../components/ios-toggle.js";

/**
 * @typedef {{ el: HTMLElement, input: HTMLInputElement, destroy: () => void }} UsernameInput
 */

/**
 * Create the messaging section with Telegram/WhatsApp toggles and username field.
 * @param {{ has_telegram?: boolean, has_whatsapp?: boolean, telegram_username?: string | null, onTelegramToggle: (checked: boolean) => void }} opts
 * @param {Array<{ destroy: () => void }>} components - push created components here for cleanup
 * @returns {{ messagingSection: ReturnType<typeof createSection>, telegramToggle: ReturnType<typeof createToggle>, whatsappToggle: ReturnType<typeof createToggle>, usernameInput: UsernameInput }}
 */
export function createMessagingSection(opts, components) {
  const { has_telegram = false, has_whatsapp = false, telegram_username, onTelegramToggle } = opts;

  const messagingSection = createSection(t("Мессенджеры", "Messenjerlar"));
  components.push(messagingSection);

  const telegramToggle = createToggle({
    label: "Telegram",
    checked: has_telegram,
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
  if (telegram_username) usernameField.value = telegram_username;
  usernameCell.appendChild(atPrefix);
  usernameCell.appendChild(usernameField);
  /** @type {UsernameInput} */
  const usernameInput = { el: usernameCell, input: usernameField, destroy() {} };
  components.push(usernameInput);

  // Hide username initially if Telegram is off
  if (!telegramToggle.isChecked()) {
    usernameInput.el.style.display = "none";
  }

  const whatsappToggle = createToggle({
    label: "WhatsApp",
    checked: has_whatsapp,
  });
  components.push(whatsappToggle);

  messagingSection.section.appendChild(telegramToggle.el);
  messagingSection.section.appendChild(usernameInput.el);
  messagingSection.section.appendChild(whatsappToggle.el);

  return { messagingSection, telegramToggle, whatsappToggle, usernameInput };
}
