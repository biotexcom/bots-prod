// @ts-check

/**
 * @typedef {{ value: string, label: string }} PickerItem
 */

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
    backBtn.className = "ios-navbar__btn ios-navbar__btn--left";
    backBtn.type = "button";
    backBtn.textContent = "\u2039 Back";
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

      const label = document.createElement("span");
      label.className = "ios-cell__label";
      label.textContent = item.label;

      const check = document.createElement("span");
      check.className = "ios-cell__check";
      check.textContent = item.value === selected ? "\u2713" : "";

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
        }
        /** @type {HTMLElement} */ (cell.querySelector(".ios-cell__check")).textContent = "\u2713";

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
