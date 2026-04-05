// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";

// --- DOM shim ---
globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    const listeners = [];
    const el = {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      childNodes: [],
      dataset: {},
      style: {},
      scrollTop: 0,
      offsetWidth: 400,
      classList: {
        _classes: new Set(),
        add(...cls) {
          for (const c of cls) this._classes.add(c);
          el.className = [...this._classes].join(" ");
        },
        remove(...cls) {
          for (const c of cls) this._classes.delete(c);
          el.className = [...this._classes].join(" ");
        },
        contains(cls) {
          return this._classes.has(cls);
        },
      },
      setAttribute(k, v) {
        el[k] = v;
      },
      getAttribute(k) {
        return el[k];
      },
      appendChild(child) {
        el.children.push(child);
        el.childNodes.push(child);
        return child;
      },
      append(...items) {
        for (const item of items) {
          el.children.push(item);
          el.childNodes.push(item);
        }
      },
      remove() {},
      querySelector() {
        return null;
      },
      querySelectorAll() {
        return [];
      },
      addEventListener(event, handler, opts) {
        listeners.push({ event, handler, opts });
      },
      removeEventListener() {},
      dispatchEvent(evt) {
        for (const l of listeners) {
          if (l.event === evt.type) l.handler(evt);
        }
      },
    };
    return el;
  },
});

globalThis.requestAnimationFrame = (cb) => {
  cb(0);
  return 0;
};

const backButtonCallbacks = [];
globalThis.Telegram = /** @type {any} */ ({
  WebApp: {
    HapticFeedback: {
      impactOccurred: mock.fn(),
      selectionChanged: mock.fn(),
      notificationOccurred: mock.fn(),
    },
    BackButton: {
      show: mock.fn(),
      hide: mock.fn(),
      onClick: mock.fn((cb) => {
        backButtonCallbacks.push(cb);
      }),
      offClick: mock.fn(),
    },
    colorScheme: "light",
  },
});

const { createNavStack } = await import("../src/nav.js");

describe("createNavStack", () => {
  /** @type {ReturnType<typeof createNavStack>} */
  let nav;
  /** @type {any} */
  let container;

  beforeEach(() => {
    container = document.createElement("div");
    backButtonCallbacks.length = 0;
    globalThis.Telegram.WebApp.BackButton.show.mock.resetCalls();
    globalThis.Telegram.WebApp.BackButton.hide.mock.resetCalls();
    globalThis.Telegram.WebApp.BackButton.onClick.mock.resetCalls();
    globalThis.Telegram.WebApp.BackButton.offClick.mock.resetCalls();
    globalThis.Telegram.WebApp.HapticFeedback.impactOccurred.mock.resetCalls();
    nav = createNavStack(container);
  });

  it("push adds a screen element to container", () => {
    nav.push("screen-1", () => {});
    assert.equal(container.children.length, 1);
    assert.ok(container.children[0].className.includes("ios-screen"));
  });

  it("push calls renderFn with screen element", () => {
    const renderFn = mock.fn(() => {});
    nav.push("screen-1", renderFn);

    assert.equal(renderFn.mock.callCount(), 1);
    const screenEl = renderFn.mock.calls[0].arguments[0];
    assert.ok(screenEl);
    assert.ok(screenEl.className.includes("ios-screen"));
  });

  it("depth increases after push", () => {
    assert.equal(nav.depth, 0);
    nav.push("screen-1", () => {});
    assert.equal(nav.depth, 1);
    nav.push("screen-2", () => {});
    assert.equal(nav.depth, 2);
  });

  it("pop removes top screen after animation", async () => {
    nav.push("root", () => {});
    nav.push("top", () => {});
    assert.equal(nav.depth, 2);

    nav.pop();
    assert.equal(nav.depth, 1);

    // Wait for animation timeout (350ms)
    await new Promise((r) => setTimeout(r, 400));
  });

  it("pop does nothing at depth 1", () => {
    nav.push("root", () => {});
    assert.equal(nav.depth, 1);

    nav.pop();
    assert.equal(nav.depth, 1);
  });

  it("popToRoot removes all screens except first", () => {
    nav.push("root", () => {});
    nav.push("second", () => {});
    nav.push("third", () => {});
    assert.equal(nav.depth, 3);

    nav.popToRoot();
    assert.equal(nav.depth, 1);
  });

  it("destroy removes all screens and clears stack", () => {
    nav.push("root", () => {});
    nav.push("second", () => {});
    assert.equal(nav.depth, 2);

    nav.destroy();
    assert.equal(nav.depth, 0);
  });

  it("push triggers haptic feedback", () => {
    nav.push("screen-1", () => {});
    assert.equal(globalThis.Telegram.WebApp.HapticFeedback.impactOccurred.mock.callCount(), 1);
    const [style] =
      globalThis.Telegram.WebApp.HapticFeedback.impactOccurred.mock.calls[0].arguments;
    assert.equal(style, "light");
  });

  it("BackButton shown when depth > 1", () => {
    nav.push("root", () => {});
    nav.push("second", () => {});
    assert.ok(globalThis.Telegram.WebApp.BackButton.show.mock.callCount() > 0);
  });

  it("BackButton hidden when depth <= 1", () => {
    nav.push("root", () => {});
    // After pushing root (depth=1), BackButton should be hidden
    assert.ok(globalThis.Telegram.WebApp.BackButton.hide.mock.callCount() > 0);
  });

  it("push calls destroy returned by renderFn on pop", async () => {
    const destroyFn = mock.fn();
    nav.push("root", () => {});
    nav.push("top", () => ({ destroy: destroyFn }));

    nav.pop();

    // Wait for animation timeout (350ms)
    await new Promise((r) => setTimeout(r, 400));
    assert.equal(destroyFn.mock.callCount(), 1);
  });

  it("popToRoot calls destroy on all popped screens", () => {
    const destroy2 = mock.fn();
    const destroy3 = mock.fn();
    nav.push("root", () => {});
    nav.push("second", () => ({ destroy: destroy2 }));
    nav.push("third", () => ({ destroy: destroy3 }));

    nav.popToRoot();
    assert.equal(destroy2.mock.callCount(), 1);
    assert.equal(destroy3.mock.callCount(), 1);
  });
});
