// @ts-check

import { FIELD_ICONS, getLang, LABELS, PLACEHOLDERS } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * Create a text input field row for grouped form.
 * @param {string} name — field key (e.g. "name", "age")
 * @param {string | number | null} value — initial value
 * @param {{ inputmode?: string, enterkeyhint?: string }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void, input: HTMLInputElement, showError: (msg: string) => void, clearError: () => void }}
 */
export function createField(name, value, opts = {}) {
  const controller = new AbortController();
  const lang = getLang();

  const row = el("div", "field-row");
  row.dataset.field = name;

  // Icon
  const icon = el("span", "field-icon");
  icon.textContent = FIELD_ICONS[name] ?? "";
  row.appendChild(icon);

  // Label
  const label = el("span", "field-label");
  label.textContent = LABELS[name]?.[lang] ?? name;
  row.appendChild(label);

  // Input
  const input = /** @type {HTMLInputElement} */ (document.createElement("input"));
  input.className = "field-input";
  input.name = name;
  input.value = value != null ? String(value) : "";
  input.autocomplete = "off";

  const ph = PLACEHOLDERS[name];
  if (ph) input.placeholder = ph[lang] ?? "";
  if (opts.inputmode) input.inputMode = opts.inputmode;
  if (opts.enterkeyhint) input.enterKeyHint = opts.enterkeyhint;

  row.appendChild(input);

  // Error slot (hidden by default, used in W2)
  const errorEl = el("div", "field-error");
  errorEl.id = `${name}-error`;
  errorEl.hidden = true;
  input.setAttribute("aria-describedby", `${name}-error`);

  const wrapper = el("div", "field-wrapper");
  wrapper.appendChild(row);
  wrapper.appendChild(errorEl);

  /** @param {string} msg */
  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = false;
    input.setAttribute("aria-invalid", "true");
    input.classList.add("invalid");
  }

  function clearError() {
    errorEl.textContent = "";
    errorEl.hidden = true;
    input.removeAttribute("aria-invalid");
    input.classList.remove("invalid");
  }

  return {
    el: wrapper,
    input,
    showError,
    clearError,
    destroy() {
      controller.abort();
    },
  };
}
