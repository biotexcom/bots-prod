// @ts-check
import { t } from "../../i18n.js";

/**
 * @typedef {{ value: string, label: string, icon?: string }} PickerItem
 */

/** Append Heroicons check SVG to an element. */
function appendCheckSvg(/** @type {HTMLElement} */ el) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", "20");
  svg.setAttribute("height", "20");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2.5");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "m4.5 12.75 6 6 9-13.5");
  svg.appendChild(path);
  el.appendChild(svg);
}

/**
 * Push a drill-down picker screen with checkmark selection.
 * @param {import("../../nav.js").NavStack} nav — navigation stack (has push/pop)
 * @param {{ title: string, items: PickerItem[], selected: string, onSelect: (value: string) => void }} options
 */
export function pushPicker(nav, { title, items, selected, onSelect }) {
  nav.push(`picker-${title}`, (screenEl) => {
    const controller = new AbortController();
    const { signal } = controller;

    // Navbar with Back + title
    const navbar = document.createElement("div");
    navbar.className = "ios-navbar";

    const backBtn = document.createElement("button");
    backBtn.className = "ios-navbar__btn ios-navbar__btn--left ios-navbar__back";
    backBtn.type = "button";
    // SVG chevron-left + text
    const backSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    backSvg.setAttribute("width", "20");
    backSvg.setAttribute("height", "20");
    backSvg.setAttribute("viewBox", "0 0 24 24");
    backSvg.setAttribute("fill", "none");
    backSvg.setAttribute("stroke", "currentColor");
    backSvg.setAttribute("stroke-width", "2.5");
    backSvg.setAttribute("stroke-linecap", "round");
    backSvg.setAttribute("stroke-linejoin", "round");
    const backPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
    backPath.setAttribute("d", "M15.75 19.5 8.25 12l7.5-7.5");
    backSvg.appendChild(backPath);
    backBtn.appendChild(backSvg);
    const backText = document.createElement("span");
    backText.textContent = t("Назад", "Orqaga");
    backBtn.appendChild(backText);
    backBtn.addEventListener("click", () => nav.pop(), { signal });

    const titleEl = document.createElement("span");
    titleEl.className = "ios-navbar__title";
    titleEl.textContent = title;

    // Empty right spacer for centering
    const spacer = document.createElement("span");
    spacer.className = "ios-navbar__btn ios-navbar__btn--right";

    navbar.append(backBtn, titleEl, spacer);
    screenEl.appendChild(navbar);

    // Scroll area below navbar
    const scroll = document.createElement("div");
    scroll.style.cssText = "flex:1;overflow-y:auto;overscroll-behavior-y:contain";

    // Header (margin-top matches section gap for spacing below navbar)
    const header = document.createElement("div");
    header.className = "ios-section-header";
    header.style.marginTop = "var(--ios-section-gap)";
    header.textContent = title.toUpperCase();

    // Section with items
    const section = document.createElement("div");
    section.className = "ios-section";

    const fragment = document.createDocumentFragment();
    for (const item of items) {
      const cell = document.createElement("button");
      cell.className = "ios-cell";
      cell.dataset.value = item.value;

      // Circle flag icon (if provided)
      if (item.icon) {
        const img = document.createElement("img");
        img.src = item.icon;
        img.width = 22;
        img.height = 22;
        img.style.cssText = "border-radius:50%;flex-shrink:0;margin-right:10px";
        cell.appendChild(img);
      }

      const label = document.createElement("span");
      label.className = "ios-cell__label";
      label.textContent = item.label;

      const check = document.createElement("span");
      check.className = "ios-cell__check";
      if (item.value === selected) appendCheckSvg(check);

      cell.appendChild(label);
      cell.appendChild(check);
      fragment.appendChild(cell);
    }
    section.appendChild(fragment);

    // Event delegation for selection
    section.addEventListener(
      "click",
      (e) => {
        const cell = /** @type {HTMLElement} */ (e.target).closest(".ios-cell");
        if (!cell) return;

        const value = /** @type {string} */ (cell.dataset.value);

        // Update checkmarks
        for (const c of section.querySelectorAll(".ios-cell__check")) {
          c.textContent = "";
          while (c.firstChild) c.firstChild.remove();
        }
        appendCheckSvg(/** @type {HTMLElement} */ (cell.querySelector(".ios-cell__check")));

        globalThis.Telegram?.WebApp?.HapticFeedback?.selectionChanged();
        onSelect(value);

        // Auto-pop after short delay (feels native)
        setTimeout(() => nav.pop(), 150);
      },
      { signal },
    );

    scroll.appendChild(header);
    scroll.appendChild(section);
    screenEl.style.display = "flex";
    screenEl.style.flexDirection = "column";
    screenEl.appendChild(scroll);

    return { destroy: () => controller.abort() };
  });
}
