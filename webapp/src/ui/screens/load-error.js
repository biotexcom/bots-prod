// @ts-check
import { getLang, TEXTS } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * Create load error screen with retry button.
 * @param {() => void} onRetry
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createLoadError(onRetry) {
  const lang = getLang();
  const container = el("div", "load-error");

  const icon = el("div", "load-error-icon", "⚠️");
  const message = el("div", "load-error-message", TEXTS.load_error[lang]);
  const retry = el("button", "load-error-retry", TEXTS.retry[lang]);
  retry.addEventListener("click", onRetry, { once: true });

  container.append(icon, message, retry);

  return {
    el: container,
    destroy() {
      container.remove();
    },
  };
}
