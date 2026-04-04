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

  // Append toast CSS inline if not already in stylesheet
  if (!document.querySelector(".toast")) {
    const style = document.createElement("style");
    style.textContent = `
      .toast {
        position: fixed;
        bottom: 70px;
        left: var(--space-md);
        right: var(--space-md);
        background: var(--destructive);
        color: #fff;
        font-size: 14px;
        font-weight: 500;
        padding: 12px var(--space-md);
        border-radius: var(--radius-toast);
        text-align: center;
        z-index: 200;
        box-shadow: 0 4px 16px rgba(255, 59, 48, 0.3);
        transition: opacity 0.3s, transform 0.3s;
      }
      .toast-hide {
        opacity: 0;
        transform: translateY(10px);
      }
    `;
    document.head.appendChild(style);
  }

  return {
    el: toast,
    destroy() {
      clearTimeout(timer);
      toast.remove();
    },
  };
}
