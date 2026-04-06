// @ts-check

const DURATION = 350;
const SNAP_BACK_DURATION = 200;
const EDGE_ZONE = 20;
const SWIPE_THRESHOLD = 0.35;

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
      topScreen.style.transition = `transform ${SNAP_BACK_DURATION}ms var(--ios-push-easing)`;
      topScreen.style.transform = "translateX(0)";

      underlyingScreen.style.transition = `transform ${SNAP_BACK_DURATION}ms var(--ios-push-easing)`;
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
      }, SNAP_BACK_DURATION);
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
