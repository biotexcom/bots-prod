// @ts-check
import { el } from "../../utils/dom.js";
import { FIELD_ICONS, LABELS, getLang, t } from "../../i18n.js";

/**
 * @typedef {{ value: string, label: string }} SelectOption
 */

/**
 * Create a native <select> field row for grouped form.
 * @param {string} name — field key
 * @param {string | number | null} value — initial selected value
 * @param {SelectOption[]} options — dropdown options
 * @param {{ enterkeyhint?: string }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void, select: HTMLSelectElement }}
 */
export function createSelectField(name, value, options, opts = {}) {
  const controller = new AbortController();
  const lang = getLang();

  const row = el("div", "field-row");
  row.dataset.field = name;

  const icon = el("span", "field-icon");
  icon.textContent = FIELD_ICONS[name] ?? "";
  row.appendChild(icon);

  const label = el("span", "field-label");
  label.textContent = LABELS[name]?.[lang] ?? name;
  row.appendChild(label);

  const selectWrap = el("div", "select-wrap");

  const select = /** @type {HTMLSelectElement} */ (document.createElement("select"));
  select.className = "field-select";
  select.name = name;

  // Placeholder option
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = t("Не выбрано", "Tanlanmagan");
  placeholder.disabled = true;
  if (value == null) placeholder.selected = true;
  select.appendChild(placeholder);

  for (const opt of options) {
    const optEl = document.createElement("option");
    optEl.value = opt.value;
    optEl.textContent = opt.label;
    if (String(value) === opt.value) optEl.selected = true;
    select.appendChild(optEl);
  }

  selectWrap.appendChild(select);
  row.appendChild(selectWrap);

  return {
    el: row,
    select,
    destroy() {
      controller.abort();
    },
  };
}
