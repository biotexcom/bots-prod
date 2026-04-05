// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";

// --- DOM tree helpers (defined before shim so shim can reference them) ---

/** @param {string} className @param {string} cls */
function hasClass(className, cls) {
  return className.split(" ").includes(cls);
}

/** @param {any} el @param {string} cls */
function findByClass(el, cls) {
  for (const child of el.children || []) {
    if (child.className && hasClass(child.className, cls)) return child;
    const found = findByClass(child, cls);
    if (found) return found;
  }
  return null;
}

/** @param {any} el @param {string} cls @returns {any[]} */
function findAllByClass(el, cls) {
  const results = [];
  for (const child of el.children || []) {
    if (child.className && hasClass(child.className, cls)) results.push(child);
    results.push(...findAllByClass(child, cls));
  }
  return results;
}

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
      disabled: false,
      type: "",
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
        return el[k] ?? null;
      },
      appendChild(child) {
        // DocumentFragment: move children into this element (like real DOM)
        if (child.tagName === "FRAGMENT" && child.children) {
          for (const c of [...child.children]) {
            c._parent = el;
            el.children.push(c);
            el.childNodes.push(c);
          }
          child.children = [];
          child.childNodes = [];
          return child;
        }
        child._parent = el;
        el.children.push(child);
        el.childNodes.push(child);
        return child;
      },
      append(...items) {
        for (const item of items) {
          item._parent = el;
          el.children.push(item);
          el.childNodes.push(item);
        }
      },
      remove() {},
      closest(sel) {
        const cls = sel.replace(".", "");
        let current = el;
        while (current) {
          if (current.className && hasClass(current.className, cls)) return current;
          current = current._parent;
        }
        return null;
      },
      querySelector(sel) {
        const cls = sel.replace(/^\./, "");
        return findByClass(el, cls);
      },
      querySelectorAll(sel) {
        const cls = sel.replace(/^\./, "");
        return findAllByClass(el, cls);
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
      _listeners: listeners,
      _parent: null,
    };
    return el;
  },
  createDocumentFragment() {
    return this.createElement("fragment");
  },
  createElementNS(_ns, tag) {
    return this.createElement(tag);
  },
});

globalThis.AbortController = class {
  constructor() {
    this.signal = { aborted: false };
  }
  abort() {
    this.signal.aborted = true;
  }
};

globalThis.Telegram = /** @type {any} */ ({
  WebApp: {
    HapticFeedback: {
      impactOccurred: mock.fn(),
      selectionChanged: mock.fn(),
      notificationOccurred: mock.fn(),
    },
  },
});

const { pushPicker } = await import("../src/ui/components/ios-picker.js");

describe("pushPicker", () => {
  const items = [
    { value: "a", label: "Alpha" },
    { value: "b", label: "Beta" },
    { value: "c", label: "Gamma" },
  ];

  /** @type {any} */
  let lastPushId;
  /** @type {any} */
  let lastScreenEl;
  /** @type {ReturnType<typeof mock.fn>} */
  let popMock;

  /** @type {any} */
  let nav;

  beforeEach(() => {
    lastPushId = null;
    lastScreenEl = null;
    popMock = mock.fn();
    nav = {
      push: mock.fn((id, renderFn) => {
        lastPushId = id;
        lastScreenEl = document.createElement("div");
        renderFn(lastScreenEl);
      }),
      pop: popMock,
    };
  });

  it("calls nav.push with picker screen id", () => {
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect: () => {} });
    assert.equal(nav.push.mock.callCount(), 1);
    assert.equal(lastPushId, "picker-Test");
  });

  it("renders items as cells in a section", () => {
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect: () => {} });

    const section = findByClass(lastScreenEl, "ios-section");
    assert.ok(section, "Should have an ios-section element");
    assert.equal(section.children.length, 3, "Should have 3 item cells");
  });

  it("shows checkmark on selected item", () => {
    pushPicker(nav, { title: "Test", items, selected: "b", onSelect: () => {} });

    const section = findByClass(lastScreenEl, "ios-section");
    const cells = section.children;

    // Cell 0 (value "a") - not selected (no SVG child)
    const check0 = findByClass(cells[0], "ios-cell__check");
    assert.equal(check0.children.length, 0);

    // Cell 1 (value "b") - selected (has SVG child)
    const check1 = findByClass(cells[1], "ios-cell__check");
    assert.equal(check1.children.length, 1);

    // Cell 2 (value "c") - not selected
    const check2 = findByClass(cells[2], "ios-cell__check");
    assert.equal(check2.children.length, 0);
  });

  it("calls onSelect when item is clicked", () => {
    const onSelect = mock.fn();
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect });

    const section = findByClass(lastScreenEl, "ios-section");
    const cell = section.children[1]; // Click "Beta" (value "b")

    // Simulate click event with target being the cell itself
    const event = { type: "click", target: cell };
    // Fire click on the section (event delegation)
    for (const l of section._listeners) {
      if (l.event === "click") l.handler(event);
    }

    assert.equal(onSelect.mock.callCount(), 1);
    assert.equal(onSelect.mock.calls[0].arguments[0], "b");
  });

  it("calls nav.pop after selection with 150ms delay", async () => {
    const onSelect = mock.fn();
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect });

    const section = findByClass(lastScreenEl, "ios-section");
    const cell = section.children[2]; // Click "Gamma" (value "c")

    const event = { type: "click", target: cell };
    for (const l of section._listeners) {
      if (l.event === "click") l.handler(event);
    }

    // pop not called immediately
    assert.equal(popMock.mock.callCount(), 0);

    // Wait for 150ms delay + buffer
    await new Promise((r) => setTimeout(r, 200));
    assert.equal(popMock.mock.callCount(), 1);
  });

  it("renders header with uppercased title", () => {
    pushPicker(nav, { title: "Cities", items, selected: "a", onSelect: () => {} });

    const header = findByClass(lastScreenEl, "ios-section-header");
    assert.ok(header, "Should have header element");
    assert.equal(header.textContent, "CITIES");
  });

  it("renders item labels correctly", () => {
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect: () => {} });

    const section = findByClass(lastScreenEl, "ios-section");
    for (let i = 0; i < items.length; i++) {
      const label = findByClass(section.children[i], "ios-cell__label");
      assert.equal(label.textContent, items[i].label);
    }
  });

  it("triggers haptic feedback on selection", () => {
    globalThis.Telegram.WebApp.HapticFeedback.selectionChanged.mock.resetCalls();
    pushPicker(nav, { title: "Test", items, selected: "a", onSelect: () => {} });

    const section = findByClass(lastScreenEl, "ios-section");
    const cell = section.children[0];
    const event = { type: "click", target: cell };
    for (const l of section._listeners) {
      if (l.event === "click") l.handler(event);
    }

    assert.equal(globalThis.Telegram.WebApp.HapticFeedback.selectionChanged.mock.callCount(), 1);
  });
});
