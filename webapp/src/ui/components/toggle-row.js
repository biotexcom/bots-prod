// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create an iOS-style toggle row with badge icon.
 * @param {string} badgeClass
 * @param {string} badgeText
 * @param {string} label
 * @param {boolean} initial
 * @param {AbortController} controller
 * @returns {{ el: HTMLElement, isChecked: () => boolean, onChange: ((on: boolean) => void) | null }}
 */
export function createToggleRow(badgeClass, badgeText, label, initial, controller) {
  const row = el("div", "toggle-row");

  const icon = el("span", "toggle-icon");
  icon.appendChild(el("span", `${badgeClass} toggle-badge-icon`, badgeText));
  row.appendChild(icon);

  row.appendChild(el("span", "toggle-label", label));

  const toggle = el("button", "toggle-switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(initial));
  toggle.appendChild(el("span", "toggle-knob"));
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
    isChecked() {
      return toggle.getAttribute("aria-checked") === "true";
    },
    set onChange(fn) {
      onChange = fn;
    },
    get onChange() {
      return onChange;
    },
  };
}
