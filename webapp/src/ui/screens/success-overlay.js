// @ts-check
import { getLang, TEXTS } from "../../i18n.js";
import { el } from "../../utils/dom.js";

/**
 * Create success overlay — green ✓ + text, auto-closes after 0.5s.
 * @param {() => void} onDone — called after 500ms delay
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSuccessOverlay(onDone) {
  const container = el("div", "success-overlay");

  const check = el("div", "success-check", "✓");
  const text = el("div", "success-text", TEXTS.success[getLang()]);
  container.append(check, text);

  const timer = setTimeout(onDone, 500);

  return {
    el: container,
    destroy() {
      clearTimeout(timer);
      container.remove();
    },
  };
}
