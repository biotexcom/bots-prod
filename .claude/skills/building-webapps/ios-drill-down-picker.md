# The iOS drill-down picker

## Drill-Down Picker

Instead of native `<select>`, push a full-screen list with checkmark on the selected item. This is how iOS Settings handles all selection (Language, Region, etc.).

```javascript
/**
 * Push a picker screen with a list of options.
 * @param {object} nav - Navigation stack from createNavStack()
 * @param {object} options
 * @param {string} options.title - Screen title
 * @param {Array<{value: string, label: string}>} options.items - Picker options
 * @param {string} options.selected - Currently selected value
 * @param {function} options.onSelect - (value) => void — called when user picks
 */
export function pushPicker(nav, { title, items, selected, onSelect }) {
  nav.push(`picker-${title}`, (screenEl) => {
    const controller = new AbortController();
    const { signal } = controller;

    // Header
    const header = document.createElement("div");
    header.className = "ios-section-header";
    header.textContent = title.toUpperCase();
    header.style.marginTop = "var(--ios-section-gap)";

    // Build list section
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
      check.style.cssText = `
        color: var(--ios-tint);
        font-size: 17px;
        font-weight: 600;
        margin-left: auto;
        flex-shrink: 0;
      `;

      cell.appendChild(label);
      cell.appendChild(check);
      section.appendChild(cell);
    }

    // Event delegation for selection
    section.addEventListener("click", (e) => {
      const cell = e.target.closest(".ios-cell");
      if (!cell) return;

      const value = cell.dataset.value;

      // Update checkmarks
      for (const check of section.querySelectorAll(".ios-cell__check")) {
        check.textContent = "";
      }
      cell.querySelector(".ios-cell__check").textContent = "\u2713";

      Telegram.WebApp.HapticFeedback.selectionChanged();
      onSelect(value);

      // Pop back after short delay (feels more native)
      setTimeout(() => nav.pop(), 150);
    }, { signal });

    screenEl.appendChild(header);
    screenEl.appendChild(section);

    return { destroy: () => controller.abort() };
  });
}
```

### Picker CSS (checkmark style)

```css
.ios-cell__check {
  color: var(--ios-tint);
  font-size: 17px;
  font-weight: 600;
  margin-left: auto;
  flex-shrink: 0;
  min-width: 20px;
  text-align: center;
}
```
