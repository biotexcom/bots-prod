// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";

// --- DOM shim (comprehensive for phone-edit + subcomponents) ---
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
      checked: false,
      type: "",
      id: "",
      name: "",
      value: "",
      placeholder: "",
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
        toggle(cls, force) {
          if (force === undefined) {
            if (this._classes.has(cls)) this._classes.delete(cls);
            else this._classes.add(cls);
          } else if (force) this._classes.add(cls);
          else this._classes.delete(cls);
          el.className = [...this._classes].join(" ");
        },
      },
      scrollTop: 0,
      offsetWidth: 400,
      setAttribute(k, v) {
        el[k] = v;
      },
      getAttribute(k) {
        return el[k] ?? null;
      },
      appendChild(child) {
        child._parent = el;
        el.children.push(child);
        el.childNodes.push(child);
        return child;
      },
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
      append(...items) {
        for (const item of items) {
          if (item && typeof item === "object") item._parent = el;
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
      focus() {},
      _listeners: listeners,
      _parent: null,
    };
    return el;
  },
  createElementNS(_ns, tag) {
    return this.createElement(tag);
  },
});

globalThis.requestAnimationFrame = (cb) => {
  cb(0);
  return 0;
};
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
    BackButton: {
      show: mock.fn(),
      hide: mock.fn(),
      onClick: mock.fn(),
      offClick: mock.fn(),
    },
    showConfirm: mock.fn(),
    colorScheme: "light",
  },
});

const { pushPhoneEdit } = await import("../src/ui/screens/phone-edit.js");

describe("pushPhoneEdit edit mode", () => {
  /** @type {any} */
  let lastScreenEl;
  /** @type {ReturnType<typeof mock.fn>} */
  let popMock;
  /** @type {any} */
  let nav;

  const phone = {
    id: 1,
    phone: "+998901234567",
    country_code: "UZ",
    is_primary: false,
    has_telegram: true,
    telegram_username: "testuser",
    has_whatsapp: true,
  };

  beforeEach(() => {
    lastScreenEl = null;
    popMock = mock.fn();
    nav = {
      push: mock.fn((_id, renderFn) => {
        lastScreenEl = document.createElement("div");
        renderFn(lastScreenEl);
      }),
      pop: popMock,
    };
  });

  it("calls nav.push with phone-edit id", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      onSave: () => {},
    });
    assert.equal(nav.push.mock.callCount(), 1);
    const [id] = nav.push.mock.calls[0].arguments;
    assert.equal(id, "phone-edit");
  });

  it("renders navbar with Cancel and Done", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      onSave: () => {},
    });

    const navbar = findByClass(lastScreenEl, "ios-navbar");
    assert.ok(navbar, "Should have navbar");

    const leftBtn = findByClass(navbar, "ios-navbar__btn--left");
    assert.ok(leftBtn, "Should have left button");
    // Cancel in Russian by default (currentLang = "ru")
    assert.ok(leftBtn.textContent.length > 0, "Left button should have text");

    const rightBtn = findByClass(navbar, "ios-navbar__btn--right");
    assert.ok(rightBtn, "Should have right button");
    assert.ok(rightBtn.textContent.length > 0, "Right button should have text");
  });

  it("pre-fills country and phone number", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      onSave: () => {},
    });

    // Country cell should show UZ flag and dial code
    const cells = findAllByClass(lastScreenEl, "ios-cell__value");
    const countryValue = cells.find((c) => c.textContent?.includes("+998"));
    assert.ok(countryValue, "Country cell should show +998");

    // Phone input should have digits
    const input = findByClass(lastScreenEl, "ios-cell__input");
    assert.ok(input, "Should have phone input");
    // stripDialCode("+998901234567", "UZ") = "901234567", formatted: "90 123-45-67"
    assert.equal(input.value, "90 123-45-67");
  });

  it("shows Make Primary button when canMakePrimary", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      canMakePrimary: true,
      onSave: () => {},
    });

    const tintLabels = findAllByClass(lastScreenEl, "ios-cell__label--tint");
    assert.ok(tintLabels.length > 0, "Should have Make Primary button with tint class");
  });

  it("shows Delete button when canDelete", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      canDelete: true,
      onSave: () => {},
      onDelete: () => {},
    });

    const destructiveLabels = findAllByClass(lastScreenEl, "ios-cell__label--destructive");
    assert.ok(destructiveLabels.length > 0, "Should have Delete button with destructive class");
  });

  it("disables Make Primary and Delete when flags are false", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      canMakePrimary: false,
      canDelete: false,
      onSave: () => {},
    });

    const tintLabels = findAllByClass(lastScreenEl, "ios-cell__label--tint");
    const destructiveLabels = findAllByClass(lastScreenEl, "ios-cell__label--destructive");
    assert.equal(tintLabels.length, 1, "Make Primary button should be visible");
    assert.equal(destructiveLabels.length, 1, "Delete button should be visible");
    // Both disabled (opacity 0.3, pointerEvents none)
    assert.equal(tintLabels[0]._parent.style.opacity, "0.3");
    assert.equal(destructiveLabels[0]._parent.style.opacity, "0.3");
  });

  it("renders title for edit mode", () => {
    pushPhoneEdit(nav, {
      phone,
      mode: "edit",
      onSave: () => {},
    });

    const title = findByClass(lastScreenEl, "ios-navbar__title");
    assert.ok(title, "Should have title");
    // Russian default: "Редактировать"
    assert.ok(title.textContent.length > 0, "Title should have text");
  });
});

describe("pushPhoneEdit add mode", () => {
  /** @type {any} */
  let lastScreenEl;
  /** @type {any} */
  let nav;

  beforeEach(() => {
    lastScreenEl = null;
    nav = {
      push: mock.fn((_id, renderFn) => {
        lastScreenEl = document.createElement("div");
        renderFn(lastScreenEl);
      }),
      pop: mock.fn(),
    };
  });

  it("renders navbar with New Phone title", () => {
    pushPhoneEdit(nav, {
      mode: "add",
      onSave: () => {},
      onAdd: () => {},
    });

    const title = findByClass(lastScreenEl, "ios-navbar__title");
    assert.ok(title, "Should have title");
    // Russian default: "Новый телефон"
    assert.ok(title.textContent.length > 0, "Title should have text");
    // Title should differ from edit mode
  });

  it("hides Make Primary and Delete buttons", () => {
    pushPhoneEdit(nav, {
      mode: "add",
      onSave: () => {},
      onAdd: () => {},
    });

    const tintLabels = findAllByClass(lastScreenEl, "ios-cell__label--tint");
    const destructiveLabels = findAllByClass(lastScreenEl, "ios-cell__label--destructive");
    assert.equal(tintLabels.length, 0, "Should not have Make Primary button in add mode");
    assert.equal(destructiveLabels.length, 0, "Should not have Delete button in add mode");
  });

  it("phone input starts empty in add mode", () => {
    pushPhoneEdit(nav, {
      mode: "add",
      onSave: () => {},
      onAdd: () => {},
    });

    const input = findByClass(lastScreenEl, "ios-cell__input");
    assert.ok(input, "Should have phone input");
    assert.equal(input.value, "", "Phone input should be empty in add mode");
  });

  it("defaults country to UZ in add mode", () => {
    pushPhoneEdit(nav, {
      mode: "add",
      onSave: () => {},
      onAdd: () => {},
    });

    const values = findAllByClass(lastScreenEl, "ios-cell__value");
    const countryValue = values.find((c) => c.textContent?.includes("+998"));
    assert.ok(countryValue, "Should default to UZ (+998)");
  });

  it("has Telegram and WhatsApp toggle cells", () => {
    pushPhoneEdit(nav, {
      mode: "add",
      onSave: () => {},
      onAdd: () => {},
    });

    const toggles = findAllByClass(lastScreenEl, "ios-toggle");
    assert.ok(toggles.length >= 2, "Should have at least 2 toggles (Telegram + WhatsApp)");
  });
});
