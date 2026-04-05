// @ts-check

/**
 * Create an iOS-style navigation bar.
 * @param {{ title: string, leftText?: string, rightText?: string, onLeft?: () => void, onRight?: () => void }} options
 * @returns {{ el: HTMLElement, setRightEnabled: (enabled: boolean) => void, destroy: () => void }}
 */
export function createNavbar({ title, leftText = "Cancel", rightText = "Done", onLeft, onRight }) {
  const controller = new AbortController();

  const navbar = document.createElement("div");
  navbar.className = "ios-navbar";

  const leftBtn = document.createElement("button");
  leftBtn.className = "ios-navbar__btn ios-navbar__btn--left";
  leftBtn.textContent = leftText;
  leftBtn.type = "button";

  const titleEl = document.createElement("span");
  titleEl.className = "ios-navbar__title";
  titleEl.textContent = title;

  const rightBtn = document.createElement("button");
  rightBtn.className = "ios-navbar__btn ios-navbar__btn--right";
  rightBtn.textContent = rightText;
  rightBtn.type = "button";

  navbar.appendChild(leftBtn);
  navbar.appendChild(titleEl);
  navbar.appendChild(rightBtn);

  if (onLeft) leftBtn.addEventListener("click", onLeft, { signal: controller.signal });
  if (onRight) rightBtn.addEventListener("click", onRight, { signal: controller.signal });

  return {
    el: navbar,
    setRightEnabled(enabled) {
      rightBtn.disabled = !enabled;
      rightBtn.style.opacity = enabled ? "" : "0.3";
    },
    destroy() {
      controller.abort();
    },
  };
}
