// @ts-check

const DURATION = 350;

/** @type {typeof globalThis.Telegram.WebApp | undefined} */
const tg = globalThis.Telegram?.WebApp;

/**
 * @typedef {{ el: HTMLElement, id: string, destroy?: () => void }} StackEntry
 */

/**
 * Creates an iOS-style navigation stack with push/pop transitions.
 * Integrates with Telegram BackButton.
 *
 * @param {HTMLElement} container - The .ios-nav container element
 * @returns {{ push: (id: string, renderFn: (screenEl: HTMLElement) => { destroy?: () => void } | void) => void, pop: () => void, popToRoot: () => void, destroy: () => void, readonly depth: number }}
 */
export function createNavStack(container) {
  /** @type {StackEntry[]} */
  const stack = [];

  /** @type {Map<HTMLElement, number>} */
  const scrollPositions = new Map();

  function onBackButton() {
    pop();
  }

  function updateBackButton() {
    tg?.BackButton?.offClick(onBackButton);
    if (stack.length > 1) {
      tg?.BackButton?.show();
      tg?.BackButton?.onClick(onBackButton);
    } else {
      tg?.BackButton?.hide();
    }
  }

  /**
   * Push a new screen onto the stack.
   *
   * @param {string} id - Screen identifier
   * @param {(screenEl: HTMLElement) => { destroy?: () => void } | void} renderFn - Renders content into the screen element
   */
  function push(id, renderFn) {
    const screenEl = document.createElement("div");
    screenEl.className = "ios-screen ios-screen--push-enter";

    const result = renderFn(screenEl);
    const destroyFn = result?.destroy;

    container.appendChild(screenEl);

    // Save scroll position and animate underlying screen
    const current = stack.length > 0 ? stack[stack.length - 1] : null;
    if (current) {
      scrollPositions.set(current.el, current.el.scrollTop);
      current.el.classList.add("ios-screen--push-exit");
      requestAnimationFrame(() => {
        current.el.classList.add("ios-screen--push-exit-active");
      });
    }

    // Double rAF to trigger enter animation
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        screenEl.classList.add("ios-screen--push-enter-active");
      });
    });

    // After animation completes
    setTimeout(() => {
      screenEl.classList.remove("ios-screen--push-enter", "ios-screen--push-enter-active");
      if (current) {
        current.el.classList.remove("ios-screen--push-exit", "ios-screen--push-exit-active");
        current.el.style.display = "none";
      }
    }, DURATION);

    stack.push({ el: screenEl, id, destroy: destroyFn });
    updateBackButton();

    tg?.HapticFeedback?.impactOccurred("light");
  }

  /**
   * Pop the top screen off the stack.
   */
  function pop() {
    if (stack.length <= 1) return;

    const top = /** @type {StackEntry} */ (stack.pop());
    const underlying = stack[stack.length - 1];

    // Show underlying screen
    underlying.el.style.display = "";

    // Animate underlying back in (double rAF for reliable transition trigger)
    underlying.el.classList.add("ios-screen--pop-enter");
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        underlying.el.classList.add("ios-screen--pop-enter-active");
      });
    });

    // Animate top screen out
    top.el.classList.add("ios-screen--pop-exit");
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        top.el.classList.add("ios-screen--pop-exit-active");
      });
    });

    // After animation completes
    setTimeout(() => {
      top.destroy?.();
      top.el.remove();
      underlying.el.classList.remove("ios-screen--pop-enter", "ios-screen--pop-enter-active");
      // Restore scroll position via double rAF (after layout settles)
      const savedScroll = scrollPositions.get(underlying.el);
      if (savedScroll !== undefined) {
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            underlying.el.scrollTop = savedScroll;
          });
        });
        scrollPositions.delete(underlying.el);
      }
    }, DURATION);

    updateBackButton();
  }

  /**
   * Pop all screens except root (instant, no animation).
   */
  function popToRoot() {
    while (stack.length > 1) {
      const entry = /** @type {StackEntry} */ (stack.pop());
      entry.destroy?.();
      entry.el.remove();
    }

    if (stack.length === 1) {
      const root = stack[0];
      root.el.style.display = "";
      root.el.classList.remove(
        "ios-screen--push-exit",
        "ios-screen--push-exit-active",
        "ios-screen--pop-enter",
        "ios-screen--pop-enter-active",
      );
    }

    scrollPositions.clear();
    updateBackButton();
  }

  /**
   * Destroy the nav stack entirely.
   */
  function destroy() {
    tg?.BackButton?.offClick(onBackButton);
    tg?.BackButton?.hide();

    for (const entry of stack) {
      entry.destroy?.();
      entry.el.remove();
    }

    stack.length = 0;
    scrollPositions.clear();
  }

  return {
    push,
    pop,
    popToRoot,
    destroy,
    get depth() {
      return stack.length;
    },
  };
}
