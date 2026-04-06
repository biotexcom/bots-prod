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
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M5 13l4 4L19 7");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.appendChild(path);
  icon.appendChild(svg);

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
