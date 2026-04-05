// @ts-check

/**
 * Create an iOS-style toggle switch.
 * @param {{ label: string, checked?: boolean, onChange?: (checked: boolean) => void }} options
 * @returns {{ el: HTMLElement, isChecked: () => boolean, setChecked: (v: boolean) => void, destroy: () => void }}
 */
export function createToggle({ label, checked = false, onChange }) {
  const tg = globalThis.Telegram?.WebApp;
  const controller = new AbortController();

  // Structure: <label class="ios-cell"> text + toggle </label>
  // Whole cell is a <label> so tapping text also toggles
  const cell = document.createElement("label");
  cell.className = "ios-cell ios-cell--static";

  const labelEl = document.createElement("span");
  labelEl.className = "ios-cell__label";
  labelEl.textContent = label;
  cell.appendChild(labelEl);

  const toggle = document.createElement("span");
  toggle.className = "ios-toggle";

  const input = document.createElement("input");
  input.type = "checkbox";
  input.className = "ios-toggle__input";
  input.checked = checked;

  const track = document.createElement("span");
  track.className = "ios-toggle__track";

  toggle.appendChild(input);
  toggle.appendChild(track);
  cell.appendChild(toggle);

  input.addEventListener(
    "change",
    () => {
      tg?.HapticFeedback?.impactOccurred("medium");
      onChange?.(input.checked);
    },
    { signal: controller.signal },
  );

  return {
    el: cell,
    isChecked() {
      return input.checked;
    },
    setChecked(v) {
      input.checked = v;
    },
    destroy() {
      controller.abort();
    },
  };
}
