// @ts-check

const DURATION = 350;
const EDGE_ZONE = 20;
const SWIPE_THRESHOLD = 0.35;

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

/**
 * Enable edge swipe back gesture.
 * @param {HTMLElement} container
 * @param {() => void} onPop - Called when swipe completes
 * @returns {{ destroy: () => void }}
 */
export function enableEdgeSwipe(container, onPop) {
  let startX = 0;
  let startY = 0;
  let tracking = false;
  let swiping = false;

  /** @type {HTMLElement | null} */
  let topScreen = null;
  /** @type {HTMLElement | null} */
  let underlyingScreen = null;

  const containerWidth = () => container.offsetWidth;

  /**
   * @param {TouchEvent} e
   */
  function onTouchStart(e) {
    const touch = e.touches[0];
    if (touch.clientX > EDGE_ZONE) return;

    // Find top and underlying screens
    const screens = container.querySelectorAll(".ios-screen");
    if (screens.length < 2) return;

    startX = touch.clientX;
    startY = touch.clientY;
    tracking = true;
    swiping = false;

    topScreen = /** @type {HTMLElement} */ (screens[screens.length - 1]);
    underlyingScreen = /** @type {HTMLElement} */ (screens[screens.length - 2]);
  }

  /**
   * @param {TouchEvent} e
   */
  function onTouchMove(e) {
    if (!tracking || !topScreen || !underlyingScreen) return;

    const touch = e.touches[0];
    const dx = touch.clientX - startX;
    const dy = touch.clientY - startY;

    // If vertical swipe is dominant, cancel tracking
    if (!swiping && Math.abs(dy) > Math.abs(dx)) {
      tracking = false;
      return;
    }

    // Only track rightward swipes
    if (dx < 0) return;

    swiping = true;

    const progress = Math.min(dx / containerWidth(), 1);

    // Move top screen with finger
    topScreen.style.transform = `translateX(${dx}px)`;
    topScreen.style.transition = "none";

    // Parallax on underlying screen
    underlyingScreen.style.display = "";
    underlyingScreen.style.transform = `translateX(${-30 + progress * 30}%)`;
    underlyingScreen.style.transition = "none";
  }

  /**
   * @param {TouchEvent} _e
   */
  function onTouchEnd(_e) {
    if (!swiping || !topScreen || !underlyingScreen) {
      tracking = false;
      return;
    }

    const currentTransform = topScreen.style.transform;
    const match = currentTransform.match(/translateX\((.+?)px\)/);
    const dx = match ? Number.parseFloat(match[1]) : 0;
    const progress = dx / containerWidth();

    if (progress >= SWIPE_THRESHOLD) {
      // Complete the swipe
      topScreen.style.transition = `transform ${DURATION}ms var(--ios-push-easing)`;
      topScreen.style.transform = `translateX(${containerWidth()}px)`;

      underlyingScreen.style.transition = `transform ${DURATION}ms var(--ios-push-easing)`;
      underlyingScreen.style.transform = "translateX(0)";

      setTimeout(() => {
        if (topScreen) {
          topScreen.style.transform = "";
          topScreen.style.transition = "";
        }
        if (underlyingScreen) {
          underlyingScreen.style.transform = "";
          underlyingScreen.style.transition = "";
        }
        onPop();
      }, DURATION);
    } else {
      // Snap back
      topScreen.style.transition = `transform ${DURATION}ms var(--ios-push-easing)`;
      topScreen.style.transform = "translateX(0)";

      underlyingScreen.style.transition = `transform ${DURATION}ms var(--ios-push-easing)`;
      underlyingScreen.style.transform = "translateX(-30%)";

      setTimeout(() => {
        if (topScreen) {
          topScreen.style.transform = "";
          topScreen.style.transition = "";
        }
        if (underlyingScreen) {
          underlyingScreen.style.display = "none";
          underlyingScreen.style.transform = "";
          underlyingScreen.style.transition = "";
        }
      }, DURATION);
    }

    tracking = false;
    swiping = false;
    topScreen = null;
    underlyingScreen = null;
  }

  container.addEventListener("touchstart", onTouchStart, { passive: true });
  container.addEventListener("touchmove", onTouchMove, { passive: true });
  container.addEventListener("touchend", onTouchEnd, { passive: true });

  return {
    destroy() {
      container.removeEventListener("touchstart", onTouchStart);
      container.removeEventListener("touchmove", onTouchMove);
      container.removeEventListener("touchend", onTouchEnd);
    },
  };
}
