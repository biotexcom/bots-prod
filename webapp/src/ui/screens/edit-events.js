// @ts-check
import { ERRORS, getLang, LABELS } from "../../i18n.js";
import { validateField } from "../../validation.js";

/**
 * @typedef {import("../components/ios-input-cell.js").default} InputCell
 */

/**
 * Wire up delegated keyboard/validation events on the form container.
 * @param {HTMLElement} container - scrollable form container
 * @param {Record<string, { input: HTMLInputElement }>} textFields - name->cell map
 * @param {{ showError: (msg: string) => void, clearError: () => void }} section1 - personal info section for error display
 * @param {AbortSignal} signal - for cleanup
 */
export function wireFormEvents(container, textFields, section1, signal) {
  const fieldOrder = ["name", "age", "height", "weight"];

  // --- iOS keyboard scroll: ensure focused input is visible ---
  container.addEventListener(
    "focusin",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      if (!textFields[input.name]) return;
      setTimeout(() => {
        input.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 300);
    },
    { signal },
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
    { signal },
  );

  // --- Validation on blur (delegated) ---
  container.addEventListener(
    "focusout",
    (e) => {
      const input = /** @type {HTMLInputElement} */ (e.target);
      const field = textFields[input.name];
      if (!field) return;
      const errorKey = validateField(input.name, input.value);
      input.setAttribute("aria-invalid", errorKey ? "true" : "false");
      if (errorKey) {
        const fieldLabel = LABELS[input.name]?.[getLang()] ?? input.name;
        section1.showError(`${fieldLabel}: ${ERRORS[errorKey]?.[getLang()] ?? errorKey}`);
      } else {
        section1.clearError();
      }
    },
    { signal },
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
        input.setAttribute("aria-invalid", "false");
        section1.clearError();
      }
    },
    { signal },
  );
}
