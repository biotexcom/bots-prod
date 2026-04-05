// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create an iOS section with header and error slot.
 * @param {string} headerText — section header (uppercased by CSS)
 * @returns {{ header: HTMLElement, section: HTMLElement, error: HTMLElement, el: HTMLElement, showError: (msg: string) => void, clearError: () => void, destroy: () => void }}
 */
export function createSection(headerText) {
  const header = el("div", "ios-section-header", headerText);
  const section = el("div", "ios-section");
  const error = el("div", "ios-section-error");
  error.setAttribute("role", "alert");

  const wrapper = el("div");
  wrapper.appendChild(header);
  wrapper.appendChild(section);
  wrapper.appendChild(error);

  return {
    header,
    section,
    error,
    el: wrapper,
    showError(msg) {
      error.textContent = msg;
    },
    clearError() {
      error.textContent = "";
    },
    destroy() {},
  };
}
