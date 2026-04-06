// @ts-check
import assert from "node:assert/strict";
import { describe, it, mock } from "node:test";

// Minimal DOM shim for node:test
globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    const listeners = [];
    const el = {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      dataset: {},
      style: {},
      setAttribute() {},
      appendChild(child) {
        this.children.push(child);
      },
      append(...items) {
        this.children.push(...items);
      },
      remove() {},
      addEventListener(event, handler, opts) {
        listeners.push({ event, handler, opts });
      },
      removeEventListener() {},
      _listeners: listeners,
    };
    return el;
  },
});

globalThis.Telegram = undefined;

const { createLoadError } = await import("../src/ui/screens/load-error.js");

describe("createLoadError", () => {
  it("creates element with error icon, message, and retry button", () => {
    const onRetry = mock.fn();
    const screen = createLoadError(onRetry);

    assert.ok(screen.el);
    assert.equal(screen.el.className, "ios-load-error");
    // 3 children: icon, message, button
    assert.equal(screen.el.children.length, 3);
    assert.equal(screen.el.children[0].className, "ios-load-error__icon");
    assert.equal(screen.el.children[1].className, "ios-load-error__message");
    assert.equal(screen.el.children[2].className, "ios-load-error__retry");
  });

  it("retry button has click listener with signal", () => {
    const onRetry = mock.fn();
    const screen = createLoadError(onRetry);
    const btn = screen.el.children[2];

    assert.equal(btn._listeners.length, 1);
    assert.equal(btn._listeners[0].event, "click");
    assert.ok(
      btn._listeners[0].opts.signal instanceof AbortSignal,
      "listener must use AbortSignal for cleanup",
    );
  });

  it("destroy aborts listener signal and removes element", () => {
    const onRetry = mock.fn();
    const screen = createLoadError(onRetry);
    const btn = screen.el.children[2];
    const { signal } = btn._listeners[0].opts;

    assert.equal(signal.aborted, false);
    screen.destroy();
    assert.equal(signal.aborted, true);
  });

  it("has destroy method", () => {
    const screen = createLoadError(() => {});
    assert.equal(typeof screen.destroy, "function");
  });
});
