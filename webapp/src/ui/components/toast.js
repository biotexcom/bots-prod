// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Show an error toast that auto-hides after duration.
 * @param {string} message
 * @param {{ duration?: number }} [opts]
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createToast(message, opts = {}) {
  const duration = opts.duration ?? 3000;

  const toast = el("div", "toast");
  toast.textContent = message;
  toast.setAttribute("role", "alert");

  const timer = setTimeout(() => {
    toast.classList.add("toast-hide");
    toast.addEventListener("transitionend", () => toast.remove(), { once: true });
  }, duration);

  return {
    el: toast,
    destroy() {
      clearTimeout(timer);
      toast.remove();
    },
  };
}
