// @ts-check

/**
 * Show an iOS-style toast notification.
 * @param {string} text — message text
 * @param {number} [duration=2000] — auto-hide after ms
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createToast(text, duration = 2000) {
  const toast = document.createElement("div");
  toast.className = "ios-toast";
  toast.setAttribute("role", "status");
  toast.setAttribute("aria-live", "polite");
  toast.textContent = text;
  document.body.appendChild(toast);

  // Trigger slide-in animation (double rAF)
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      toast.classList.add("ios-toast--visible");
    });
  });

  // Auto-hide
  const timer = setTimeout(() => {
    toast.classList.remove("ios-toast--visible");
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
