// @ts-check

/**
 * @typedef {{
 *   label: string,
 *   name: string,
 *   value?: string | number | null,
 *   icon?: HTMLElement,
 *   placeholder?: string,
 *   inputmode?: string,
 *   enterkeyhint?: string,
 *   autocomplete?: string,
 * }} InputCellOptions
 */

/**
 * Create an iOS-style input cell (label left, input right-aligned).
 * @param {InputCellOptions} options
 * @returns {{ el: HTMLElement, input: HTMLInputElement, destroy: () => void }}
 */
export function createInputCell(options) {
  const { label, name, value, icon, placeholder, inputmode, enterkeyhint, autocomplete } = options;

  const cell = document.createElement("div");
  cell.className = "ios-cell ios-cell--input";
  if (icon) cell.classList.add("ios-cell--has-icon");

  if (icon) cell.appendChild(icon);

  const labelEl = document.createElement("label");
  labelEl.className = "ios-cell__label";
  labelEl.textContent = label;
  labelEl.setAttribute("for", name);
  cell.appendChild(labelEl);

  const input = document.createElement("input");
  input.className = "ios-cell__input";
  input.id = name;
  input.name = name;
  input.type = "text";
  input.placeholder = placeholder ?? "\u2014";
  if (value != null) input.value = String(value);
  input.setAttribute("aria-invalid", "false");
  if (inputmode) input.setAttribute("inputmode", inputmode);
  if (enterkeyhint) input.setAttribute("enterkeyhint", enterkeyhint);
  if (autocomplete) input.setAttribute("autocomplete", autocomplete);
  cell.appendChild(input);

  return {
    el: cell,
    input,
    destroy() {
      /* no listeners to clean up */
    },
  };
}
