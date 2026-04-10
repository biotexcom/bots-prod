// @ts-check
import { mock } from "node:test";

// --- DOM tree query helpers ---

/** @param {string} className @param {string} cls */
function hasClass(className, cls) {
  return className.split(" ").includes(cls);
}

/**
 * Find first descendant with the given CSS class.
 * @param {any} el
 * @param {string} cls
 * @returns {any}
 */
export function findByClass(el, cls) {
  for (const child of el.children || []) {
    if (child.className && hasClass(child.className, cls)) return child;
    const found = findByClass(child, cls);
    if (found) return found;
  }
  return null;
}

/**
 * Find all descendants with the given CSS class.
 * @param {any} el
 * @param {string} cls
 * @returns {any[]}
 */
export function findAllByClass(el, cls) {
  const results = [];
  for (const child of el.children || []) {
    if (child.className && hasClass(child.className, cls)) results.push(child);
    results.push(...findAllByClass(child, cls));
  }
  return results;
}

/**
 * Set up a minimal DOM environment on globalThis.document.
 * Supports: createElement, createElementNS, createDocumentFragment, body.
 *
 * Elements support: className, classList (add/remove/contains/toggle),
 * textContent, style, children, childNodes, appendChild, append, insertBefore,
 * remove, querySelector, querySelectorAll, setAttribute, getAttribute,
 * addEventListener (with signal support), removeEventListener, dispatchEvent,
 * dataset, scrollTop, offsetWidth, closest, focus, disabled, checked, type,
 * id, name, value, placeholder.
 */
export function setupDom() {
  /** @param {string} tag */
  function createElement(tag) {
    /** @type {Array<{ event: string, handler: Function, opts: any }>} */
    const listeners = [];
    const el = {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: /** @type {any[]} */ ([]),
      childNodes: /** @type {any[]} */ ([]),
      dataset: /** @type {Record<string, string>} */ ({}),
      style: /** @type {Record<string, string>} */ ({}),
      disabled: false,
      checked: false,
      type: "",
      id: "",
      name: "",
      value: "",
      placeholder: "",
      scrollTop: 0,
      offsetWidth: 400,
      classList: {
        _classes: /** @type {Set<string>} */ (new Set()),
        /** @param {...string} cls */
        add(...cls) {
          for (const c of cls) this._classes.add(c);
          el.className = [...this._classes].join(" ");
        },
        /** @param {...string} cls */
        remove(...cls) {
          for (const c of cls) this._classes.delete(c);
          el.className = [...this._classes].join(" ");
        },
        /** @param {string} cls */
        contains(cls) {
          return this._classes.has(cls);
        },
        /**
         * @param {string} cls
         * @param {boolean} [force]
         */
        toggle(cls, force) {
          if (force === undefined) {
            if (this._classes.has(cls)) this._classes.delete(cls);
            else this._classes.add(cls);
          } else if (force) this._classes.add(cls);
          else this._classes.delete(cls);
          el.className = [...this._classes].join(" ");
        },
      },
      /** @param {string} k @param {string} v */
      setAttribute(k, v) {
        el[k] = v;
      },
      /** @param {string} k */
      getAttribute(k) {
        return el[k] ?? null;
      },
      /** @param {any} child */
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
      /** @param {any} newChild @param {any} refChild */
      insertBefore(newChild, refChild) {
        const idx = el.children.indexOf(refChild);
        if (idx >= 0) {
          el.children.splice(idx, 0, newChild);
          el.childNodes.splice(idx, 0, newChild);
        } else {
          el.children.push(newChild);
          el.childNodes.push(newChild);
        }
        if (newChild && typeof newChild === "object") newChild._parent = el;
        return newChild;
      },
      /** @param {...any} items */
      append(...items) {
        for (const item of items) {
          if (item && typeof item === "object") item._parent = el;
          el.children.push(item);
          el.childNodes.push(item);
        }
      },
      remove() {},
      /** @param {string} sel */
      closest(sel) {
        const cls = sel.replace(".", "");
        let current = /** @type {any} */ (el);
        while (current) {
          if (current.className && hasClass(current.className, cls)) return current;
          current = current._parent;
        }
        return null;
      },
      /** @param {string} sel */
      querySelector(sel) {
        const cls = sel.replace(/^\./, "");
        return findByClass(el, cls);
      },
      /** @param {string} sel */
      querySelectorAll(sel) {
        const cls = sel.replace(/^\./, "");
        return findAllByClass(el, cls);
      },
      /**
       * @param {string} event
       * @param {Function} handler
       * @param {any} [opts]
       */
      addEventListener(event, handler, opts) {
        // Respect AbortSignal — if already aborted, skip
        const signal = opts?.signal;
        if (signal?.aborted) return;
        const entry = { event, handler, opts };
        listeners.push(entry);
        // Wire up signal abort to remove the listener
        if (signal && typeof signal.addEventListener === "function") {
          signal.addEventListener("abort", () => {
            const idx = listeners.indexOf(entry);
            if (idx >= 0) listeners.splice(idx, 1);
          });
        }
      },
      removeEventListener() {},
      /** @param {{ type: string }} evt */
      dispatchEvent(evt) {
        for (const l of [...listeners]) {
          if (l.event === evt.type) l.handler(evt);
        }
      },
      focus() {},
      _listeners: listeners,
      _parent: /** @type {any} */ (null),
    };
    return el;
  }

  const body = createElement("body");

  globalThis.document = /** @type {any} */ ({
    createElement,
    /** @param {string} _ns @param {string} tag */
    createElementNS(_ns, tag) {
      return createElement(tag);
    },
    createDocumentFragment() {
      return createElement("fragment");
    },
    /** @param {string} id @returns {any} */
    getElementById(id) {
      /** @param {any} node @returns {any} */
      function walk(node) {
        if (node.id === id) return node;
        for (const child of node.children || []) {
          const found = walk(child);
          if (found) return found;
        }
        return null;
      }
      return walk(body);
    },
    body,
  });
}

/**
 * Set up globalThis.Telegram with mock WebApp (HapticFeedback, BackButton, MainButton, etc.).
 * Returns the mock object for assertions and reset.
 */
export function setupTelegram() {
  const backButtonCallbacks = /** @type {Function[]} */ ([]);
  const tg = {
    WebApp: {
      HapticFeedback: {
        impactOccurred: mock.fn(),
        selectionChanged: mock.fn(),
        notificationOccurred: mock.fn(),
      },
      BackButton: {
        show: mock.fn(),
        hide: mock.fn(),
        onClick: mock.fn((/** @type {Function} */ cb) => {
          backButtonCallbacks.push(cb);
        }),
        offClick: mock.fn(),
      },
      MainButton: {
        show: mock.fn(),
        hide: mock.fn(),
        setText: mock.fn(),
        onClick: mock.fn(),
        offClick: mock.fn(),
        showProgress: mock.fn(),
        hideProgress: mock.fn(),
        setParams: mock.fn(),
        isActive: true,
        isVisible: false,
      },
      showConfirm: mock.fn(),
      close: mock.fn(),
      ready: mock.fn(),
      expand: mock.fn(),
      disableVerticalSwipes: mock.fn(),
      enableClosingConfirmation: mock.fn(),
      disableClosingConfirmation: mock.fn(),
      colorScheme: "light",
      initData: "mock-init-data",
      initDataUnsafe: { user: { id: 123, language_code: "ru" } },
    },
    _backButtonCallbacks: backButtonCallbacks,
  };
  globalThis.Telegram = /** @type {any} */ (tg);
  return tg;
}

/**
 * Set up globalThis.requestAnimationFrame as a synchronous shim.
 * Calls the callback immediately with timestamp 0.
 */
export function setupRequestAnimationFrame() {
  globalThis.requestAnimationFrame = (/** @type {FrameRequestCallback} */ cb) => {
    cb(0);
    return 0;
  };
}

/**
 * Set up mock timers (setTimeout/clearTimeout) that execute synchronously.
 * NOTE: This is an opt-in shim. Most tests use real setTimeout.
 * Returns an object with `flush()` to fire all pending timers.
 */
export function setupTimers() {
  /** @type {Array<{ id: number, cb: Function, delay: number }>} */
  const pending = [];
  let nextId = 1;

  globalThis.setTimeout = /** @type {any} */ (
    (/** @type {Function} */ cb, /** @type {number} */ delay) => {
      const id = nextId++;
      pending.push({ id, cb, delay });
      return id;
    }
  );

  globalThis.clearTimeout = /** @type {any} */ (
    (/** @type {number} */ id) => {
      const idx = pending.findIndex((t) => t.id === id);
      if (idx >= 0) pending.splice(idx, 1);
    }
  );

  return {
    /** Fire all pending timers in order. */
    flush() {
      const copy = [...pending];
      pending.length = 0;
      for (const t of copy) t.cb();
    },
    /** @returns {number} Number of pending timers. */
    get count() {
      return pending.length;
    },
  };
}
