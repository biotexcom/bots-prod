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

  return {
    header,
    section,
    error,
    /**
     * Append header + section + error as siblings into a parent container.
     * No wrapper div — CSS sibling selectors (.ios-section + .ios-section-header) need direct siblings.
     * @param {HTMLElement} parent
     */
    appendTo(parent) {
      parent.appendChild(header);
      parent.appendChild(section);
      parent.appendChild(error);
    },
    showError(msg) {
      error.textContent = msg;
    },
    clearError() {
      error.textContent = "";
    },
    destroy() {},
  };
}
