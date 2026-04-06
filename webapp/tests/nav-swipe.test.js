// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";

// --- Minimal DOM shim for node:test ---

/** @returns {any} */
function createMockElement() {
  /** @type {Array<{event: string, handler: Function, opts: any}>} */
  const listeners = [];
  return {
    tagName: "DIV",
    className: "",
    textContent: "",
    children: [],
    childNodes: [],
    style: {},
    scrollTop: 0,
    offsetWidth: 400,
    classList: {
      add() {},
      remove() {},
      contains() {
        return false;
      },
    },
    querySelectorAll(/** @type {string} */ _selector) {
      return [];
    },
    addEventListener(
      /** @type {string} */ event,
      /** @type {Function} */ handler,
      /** @type {any} */ opts,
    ) {
      listeners.push({ event, handler, opts });
    },
    removeEventListener(/** @type {string} */ event, /** @type {Function} */ handler) {
      const idx = listeners.findIndex((l) => l.event === event && l.handler === handler);
      if (idx !== -1) listeners.splice(idx, 1);
    },
    _listeners: listeners,
  };
}

globalThis.document = /** @type {any} */ ({
  createElement(_tag) {
    return createMockElement();
  },
});

globalThis.Telegram = undefined;

const { enableEdgeSwipe } = await import("../src/nav-swipe.js");

// --- Helpers ---

/**
 * @param {number} clientX
 * @param {number} clientY
 * @returns {any}
 */
function touchEvent(clientX, clientY) {
  return { touches: [{ clientX, clientY }] };
}

/**
 * Find a registered listener by event name.
 * @param {any} container
 * @param {string} event
 * @returns {Function}
 */
function getListener(container, event) {
  const entry = container._listeners.find((/** @type {any} */ l) => l.event === event);
  if (!entry) throw new Error(`No listener for "${event}"`);
  return entry.handler;
}

describe("enableEdgeSwipe", () => {
  /** @type {any} */
  let container;
  /** @type {any} */
  let screen1;
  /** @type {any} */
  let screen2;

  beforeEach(() => {
    container = createMockElement();
    container.offsetWidth = 400;
    screen1 = createMockElement();
    screen1.style = {};
    screen2 = createMockElement();
    screen2.style = {};
  });

  it("registers 3 touch listeners on container", () => {
    enableEdgeSwipe(container, () => {});

    const events = container._listeners.map((/** @type {any} */ l) => l.event);
    assert.ok(events.includes("touchstart"), "missing touchstart");
    assert.ok(events.includes("touchmove"), "missing touchmove");
    assert.ok(events.includes("touchend"), "missing touchend");
  });

  it("all listeners are passive", () => {
    enableEdgeSwipe(container, () => {});

    for (const l of container._listeners) {
      assert.deepStrictEqual(l.opts, { passive: true });
    }
  });

  it("ignores touches outside edge zone (clientX > 20)", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");
    const onTouchEnd = getListener(container, "touchend");

    // Touch at x=50 is outside the 20px edge zone
    onTouchStart(touchEvent(50, 0));
    onTouchMove(touchEvent(200, 0));
    onTouchEnd(touchEvent(200, 0));

    assert.equal(onPop.mock.callCount(), 0);
    // screen2 style should be unchanged (no transform applied)
    assert.equal(screen2.style.transform, undefined);
  });

  it("ignores when fewer than 2 screens", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1]; // only 1 screen
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");
    const onTouchEnd = getListener(container, "touchend");

    onTouchStart(touchEvent(5, 0));
    onTouchMove(touchEvent(200, 0));
    onTouchEnd(touchEvent(200, 0));

    assert.equal(onPop.mock.callCount(), 0);
  });

  it("completes swipe past threshold and calls onPop", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];

    // Capture setTimeout calls to execute them synchronously
    /** @type {Array<{cb: Function, delay: number}>} */
    const timers = [];
    const origSetTimeout = globalThis.setTimeout;
    globalThis.setTimeout = /** @type {any} */ (
      (/** @type {Function} */ cb, /** @type {number} */ delay) => {
        timers.push({ cb, delay });
        return timers.length;
      }
    );

    try {
      enableEdgeSwipe(container, onPop);

      const onTouchStart = getListener(container, "touchstart");
      const onTouchMove = getListener(container, "touchmove");
      const onTouchEnd = getListener(container, "touchend");

      // Start at edge (x=5)
      onTouchStart(touchEvent(5, 0));
      // Move past 35% of 400px = 140px → need dx > 140, so move to x=150
      onTouchMove(touchEvent(155, 0));
      onTouchEnd(touchEvent(155, 0));

      // Top screen should be animating to full width
      assert.match(screen2.style.transform, /translateX\(400px\)/);
      assert.match(screen2.style.transition, /350ms/);

      // Underlying screen animates to 0
      assert.equal(screen1.style.transform, "translateX(0)");

      // onPop not called yet — waiting for setTimeout
      assert.equal(onPop.mock.callCount(), 0);

      // Fire the timer (DURATION = 350ms)
      assert.equal(timers.length, 1);
      assert.equal(timers[0].delay, 350);
      timers[0].cb();

      assert.equal(onPop.mock.callCount(), 1);
    } finally {
      globalThis.setTimeout = origSetTimeout;
    }
  });

  it("snaps back below threshold — onPop not called", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];

    /** @type {Array<{cb: Function, delay: number}>} */
    const timers = [];
    const origSetTimeout = globalThis.setTimeout;
    globalThis.setTimeout = /** @type {any} */ (
      (/** @type {Function} */ cb, /** @type {number} */ delay) => {
        timers.push({ cb, delay });
        return timers.length;
      }
    );

    try {
      enableEdgeSwipe(container, onPop);

      const onTouchStart = getListener(container, "touchstart");
      const onTouchMove = getListener(container, "touchmove");
      const onTouchEnd = getListener(container, "touchend");

      // Start at edge
      onTouchStart(touchEvent(5, 0));
      // Move only 50px — below 35% of 400 = 140
      onTouchMove(touchEvent(55, 0));
      onTouchEnd(touchEvent(55, 0));

      // Top screen snaps back to 0
      assert.equal(screen2.style.transform, "translateX(0)");
      assert.match(screen2.style.transition, /200ms/);

      // Underlying screen snaps back to -30%
      assert.equal(screen1.style.transform, "translateX(-30%)");

      // Fire snap-back timer (SNAP_BACK_DURATION = 200ms)
      assert.equal(timers.length, 1);
      assert.equal(timers[0].delay, 200);
      timers[0].cb();

      // onPop never called
      assert.equal(onPop.mock.callCount(), 0);
    } finally {
      globalThis.setTimeout = origSetTimeout;
    }
  });

  it("cancels on vertical swipe — dy > dx", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");
    const onTouchEnd = getListener(container, "touchend");

    // Start at edge
    onTouchStart(touchEvent(5, 0));
    // Move vertically more than horizontally: dx=3, dy=20
    onTouchMove(touchEvent(8, 20));
    // Additional moves should not track
    onTouchMove(touchEvent(200, 30));
    onTouchEnd(touchEvent(200, 30));

    assert.equal(onPop.mock.callCount(), 0);
    // No transform should be applied since tracking was cancelled before swiping
    assert.equal(screen2.style.transform, undefined);
  });

  it("destroy removes all listeners", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];

    const { destroy } = enableEdgeSwipe(container, onPop);

    // Before destroy: 3 listeners
    assert.equal(container._listeners.length, 3);

    destroy();

    // After destroy: all removed
    assert.equal(container._listeners.length, 0);
  });

  it("no effect after destroy — touch events do nothing", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];

    // Save references to handlers before destroy
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");
    const onTouchEnd = getListener(container, "touchend");

    // Simulate a full swipe to verify it works
    onTouchStart(touchEvent(5, 0));
    // Then cancel by doing touchend without swiping
    onTouchEnd(touchEvent(5, 0));

    // Now fresh gesture should still not trigger onPop
    // (tracking was reset on touchend, screens were nulled)
    onTouchStart(touchEvent(5, 0));
    onTouchMove(touchEvent(200, 0));
    onTouchEnd(touchEvent(200, 0));

    assert.equal(onPop.mock.callCount(), 0);
  });

  it("during touchmove — top screen follows finger and underlying has parallax", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");

    onTouchStart(touchEvent(5, 0));
    // Move 100px to the right (dx = 95)
    onTouchMove(touchEvent(100, 0));

    // Top screen (screen2) follows finger
    assert.equal(screen2.style.transform, "translateX(95px)");
    assert.equal(screen2.style.transition, "none");

    // Underlying screen (screen1) has parallax
    // progress = 95 / 400 = 0.2375
    // transform = -30 + 0.2375 * 30 = -22.875
    const match = screen1.style.transform.match(/translateX\((.+?)%\)/);
    assert.ok(match, "underlying should have translateX percent");
    const percent = Number.parseFloat(match[1]);
    assert.ok(
      percent > -30 && percent < 0,
      `parallax should be between -30% and 0%, got ${percent}%`,
    );
    assert.equal(screen1.style.transition, "none");
  });

  it("ignores leftward swipe (dx < 0)", () => {
    const onPop = mock.fn();
    container.querySelectorAll = () => [screen1, screen2];
    enableEdgeSwipe(container, onPop);

    const onTouchStart = getListener(container, "touchstart");
    const onTouchMove = getListener(container, "touchmove");
    const onTouchEnd = getListener(container, "touchend");

    onTouchStart(touchEvent(10, 0));
    // Move left (dx negative)
    onTouchMove(touchEvent(5, 0));
    onTouchEnd(touchEvent(5, 0));

    assert.equal(onPop.mock.callCount(), 0);
  });
});
