// @ts-check
import { getLang, TEXTS } from "../../i18n.js";

/**
 * Create load error screen with retry button (iOS style).
 * @param {() => void} onRetry
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createLoadError(onRetry) {
  const lang = getLang();
  const ac = new AbortController();
  const container = document.createElement("div");
  container.className = "ios-load-error";

  const icon = document.createElement("div");
  icon.className = "ios-load-error__icon";
  icon.textContent = "\u26A0\uFE0F";

  const message = document.createElement("div");
  message.className = "ios-load-error__message";
  message.textContent = TEXTS.load_error[lang];

  const retry = document.createElement("button");
  retry.className = "ios-load-error__retry";
  retry.textContent = TEXTS.retry[lang];
  retry.addEventListener("click", onRetry, { once: true, signal: ac.signal });

  container.append(icon, message, retry);

  return {
    el: container,
    destroy() {
      ac.abort();
      container.remove();
    },
  };
}
