// @ts-check
import { el } from "../../utils/dom.js";

/**
 * @typedef {{
 *   label: string,
 *   value?: string,
 *   icon?: HTMLElement,
 *   chevron?: boolean,
 *   variant?: "static" | "input" | "action" | "centered",
 *   onClick?: () => void,
 * }} CellOptions
 */

/**
 * Create an iOS-style cell row.
 * @param {CellOptions} options
 * @returns {{ el: HTMLElement, setValue: (v: string) => void, destroy: () => void }}
 */
export function createCell(options) {
  const { label, value, icon, chevron = false, variant, onClick } = options;

  // Create button or div depending on interactivity
  const cell = document.createElement(onClick || chevron ? "button" : "div");
  cell.className = "ios-cell";
  if (icon) cell.classList.add("ios-cell--has-icon");
  if (variant) cell.classList.add(`ios-cell--${variant}`);

  if (icon) cell.appendChild(icon);

  const labelEl = el("span", "ios-cell__label", label);
  cell.appendChild(labelEl);

  const valueEl = el("span", "ios-cell__value", value ?? "");
  cell.appendChild(valueEl);

  if (chevron) {
    const chevronEl = el("span", "ios-cell__chevron");
    chevronEl.setAttribute("aria-hidden", "true");
    cell.appendChild(chevronEl);
  }

  const controller = new AbortController();
  if (onClick) {
    cell.addEventListener("click", onClick, { signal: controller.signal });
  }

  return {
    el: cell,
    setValue(v) {
      valueEl.textContent = v;
    },
    destroy() {
      controller.abort();
    },
  };
}
