// @ts-check
import { getLang, TEXTS } from "../../i18n.js";

/**
 * Create success overlay -- green checkmark + text, auto-closes after 0.5s.
 * @param {() => void} onDone - called after 500ms delay
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSuccessOverlay(onDone) {
  const container = document.createElement("div");
  container.className = "ios-success-overlay";

  const icon = document.createElement("div");
  icon.className = "ios-success-overlay__icon";
  icon.textContent = "\u2713";

  const text = document.createElement("div");
  text.className = "ios-success-overlay__text";
  text.textContent = TEXTS.success[getLang()];

  container.append(icon, text);

  const timer = setTimeout(onDone, 500);

  return {
    el: container,
    destroy() {
      clearTimeout(timer);
      container.remove();
    },
  };
}
