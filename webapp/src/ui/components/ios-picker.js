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

    // Scroll container for the picker list
    const scroll = document.createElement("div");
    scroll.className = "scroll-container";

    // Header
    const header = document.createElement("div");
    header.className = "ios-section-header";
    header.textContent = title.toUpperCase();
    header.style.marginTop = "var(--ios-section-gap)";

    // Section with items
    const section = document.createElement("div");
    section.className = "ios-section";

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
      section.appendChild(cell);
    }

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
    screenEl.appendChild(scroll);

    return { destroy: () => controller.abort() };
  });
}
