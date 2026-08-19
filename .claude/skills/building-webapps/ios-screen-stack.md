# The iOS screen stack in JavaScript

## Contents

- [Screen Stack JS](#screen-stack-js)

## Screen Stack JS

```javascript
/**
 * Creates an iOS-style navigation stack with push/pop transitions.
 * Integrates with Telegram BackButton.
 *
 * @param {HTMLElement} container - The .ios-nav container element
 * @returns {object} Navigation controller with push(), pop(), and destroy()
 */
export function createNavStack(container) {
  const tg = Telegram.WebApp;
  const stack = []; // Array of { el, id, destroy?, scrollTop? }
  const scrollPositions = new Map(); // screen id -> scrollTop
  const DURATION = 350;

  function onBackButton() {
    pop();
  }

  function updateBackButton() {
    if (stack.length > 1) {
      tg.BackButton.show();
      tg.BackButton.onClick(onBackButton);
    } else {
      tg.BackButton.offClick(onBackButton);
      tg.BackButton.hide();
    }
  }

  /**
   * Push a new screen onto the stack with slide-in animation.
   * @param {string} id - Unique screen identifier
   * @param {function} renderFn - (screenEl) => { destroy? } — renders content into screenEl
   */
  function push(id, renderFn) {
    const screenEl = document.createElement("div");
    screenEl.className = "ios-screen ios-screen--push-enter";
    screenEl.dataset.screenId = id;

    const result = renderFn(screenEl) || {};
    container.appendChild(screenEl);

    // Save scroll position of current screen before pushing
    const current = stack.at(-1);
    if (current) {
      scrollPositions.set(current.id, current.el.scrollTop);
      current.el.classList.add("ios-screen--push-exit");
      requestAnimationFrame(() => {
        current.el.classList.add("ios-screen--push-exit-active");
      });
    }

    // Animate new screen in
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        screenEl.classList.add("ios-screen--push-enter-active");
      });
    });

    // After animation: clean up classes
    setTimeout(() => {
      screenEl.classList.remove("ios-screen--push-enter", "ios-screen--push-enter-active");
      if (current) {
        current.el.classList.remove("ios-screen--push-exit", "ios-screen--push-exit-active");
        current.el.style.display = "none"; // hide for performance
      }
    }, DURATION);

    stack.push({ el: screenEl, id, destroy: result.destroy });
    updateBackButton();

    tg.HapticFeedback.impactOccurred("light");
  }

  /** Pop the top screen with slide-out animation. */
  function pop() {
    if (stack.length <= 1) return; // can't pop root

    const top = stack.pop();
    const under = stack.at(-1);

    // Show underlying screen
    if (under) {
      under.el.style.display = "";
      under.el.classList.add("ios-screen--pop-enter");
      requestAnimationFrame(() => {
        under.el.classList.add("ios-screen--pop-enter-active");
      });
    }

    // Animate top screen out
    top.el.classList.add("ios-screen--pop-exit");
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        top.el.classList.add("ios-screen--pop-exit-active");
      });
    });

    // After animation: remove top screen, restore scroll position
    setTimeout(() => {
      top.destroy?.();
      top.el.remove();
      if (under) {
        under.el.classList.remove("ios-screen--pop-enter", "ios-screen--pop-enter-active");
        // Restore scroll position (double rAF waits for layout)
        const savedScroll = scrollPositions.get(under.id) ?? 0;
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            under.el.scrollTop = savedScroll;
            scrollPositions.delete(under.id);
          });
        });
      }
    }, DURATION);

    updateBackButton();
  }

  /** Pop to root (clear entire stack except first). */
  function popToRoot() {
    while (stack.length > 1) {
      const top = stack.pop();
      top.destroy?.();
      top.el.remove();
    }
    if (stack.length > 0) {
      stack[0].el.style.display = "";
    }
    updateBackButton();
  }

  /** Clean up all screens and BackButton. */
  function destroy() {
    tg.BackButton.offClick(onBackButton);
    tg.BackButton.hide();
    for (const s of stack) {
      s.destroy?.();
      s.el.remove();
    }
    stack.length = 0;
  }

  return { push, pop, popToRoot, destroy, get depth() { return stack.length; } };
}
```
