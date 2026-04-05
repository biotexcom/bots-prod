// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";

// --- DOM shim ---
globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    const el = {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      childNodes: [],
      style: {},
      setAttribute(k, v) {
        el[k] = v;
      },
      getAttribute(k) {
        return el[k] ?? null;
      },
      appendChild(child) {
        el.children.push(child);
        el.childNodes.push(child);
        return child;
      },
    };
    return el;
  },
  createElementNS(_ns, tag) {
    return this.createElement(tag);
  },
});

globalThis.Telegram = undefined;

const { ICONS, createIcon, createAddPhoneIcon } = await import("../src/ui/icons.js");

describe("ICONS", () => {
  const EXPECTED_FIELDS = [
    "name",
    "age",
    "height",
    "weight",
    "city",
    "blood_type",
    "children_count",
    "cesarean_count",
    "phone",
    "star",
  ];

  it("has entries for all 9 field types", () => {
    for (const field of EXPECTED_FIELDS) {
      assert.ok(ICONS[field], `Missing icon for ${field}`);
      assert.ok(ICONS[field].path, `Missing path for ${field}`);
      assert.ok(ICONS[field].color, `Missing color for ${field}`);
    }
  });

  it("each color is a valid hex color", () => {
    for (const [name, def] of Object.entries(ICONS)) {
      assert.match(def.color, /^#[0-9A-Fa-f]{6}$/, `Invalid color for ${name}: ${def.color}`);
    }
  });

  it("each path is a non-empty string", () => {
    for (const [name, def] of Object.entries(ICONS)) {
      assert.equal(typeof def.path, "string", `Path for ${name} is not a string`);
      assert.ok(def.path.length > 0, `Path for ${name} is empty`);
    }
  });

  it("has exactly 10 icon definitions", () => {
    assert.equal(Object.keys(ICONS).length, EXPECTED_FIELDS.length);
  });
});

describe("createIcon", () => {
  it("returns span with ios-cell__icon class", () => {
    const icon = createIcon("name");
    assert.equal(icon.tagName, "SPAN");
    assert.equal(icon.className, "ios-cell__icon");
  });

  it("sets background color from icon definition", () => {
    const icon = createIcon("name");
    assert.equal(icon.style.background, ICONS.name.color);
  });

  it("creates SVG with correct attributes", () => {
    const icon = createIcon("name");
    const svg = icon.children[0];
    assert.equal(svg.tagName, "SVG");
    assert.equal(svg.width, "18");
    assert.equal(svg.height, "18");
    assert.equal(svg.viewBox, "0 0 24 24");
    assert.equal(svg["aria-hidden"], "true");
  });

  it("SVG has path child with d attribute", () => {
    const icon = createIcon("age");
    const svg = icon.children[0];
    const path = svg.children[0];
    assert.equal(path.tagName, "PATH");
    assert.equal(path.d, ICONS.age.path);
  });

  it("fill icon sets fill=white and stroke=none", () => {
    // name has fill: true
    const icon = createIcon("name");
    const svg = icon.children[0];
    assert.equal(svg.fill, "white");
    assert.equal(svg.stroke, "none");
  });

  it("stroke icon sets fill=none and stroke=white", () => {
    // height has no fill property (stroke mode)
    const icon = createIcon("height");
    const svg = icon.children[0];
    assert.equal(svg.fill, "none");
    assert.equal(svg.stroke, "white");
    assert.equal(svg["stroke-width"], "1.5");
  });

  it("returns empty span for unknown icon name", () => {
    const icon = createIcon("nonexistent");
    assert.equal(icon.tagName, "SPAN");
    assert.equal(icon.className, "");
    assert.equal(icon.children.length, 0);
  });
});

describe("createAddPhoneIcon", () => {
  it("returns span without ios-cell__icon class", () => {
    const icon = createAddPhoneIcon();
    assert.equal(icon.tagName, "SPAN");
    assert.notEqual(icon.className, "ios-cell__icon");
  });

  it("creates SVG with currentColor fill", () => {
    const icon = createAddPhoneIcon();
    const svg = icon.children[0];
    assert.equal(svg.tagName, "SVG");
    assert.equal(svg.fill, "currentColor");
  });

  it("has inline flex styling for alignment", () => {
    const icon = createAddPhoneIcon();
    assert.equal(icon.style.display, "inline-flex");
    assert.equal(icon.style.width, "29px");
    assert.equal(icon.style.height, "29px");
  });

  it("SVG has correct dimensions", () => {
    const icon = createAddPhoneIcon();
    const svg = icon.children[0];
    assert.equal(svg.width, "22");
    assert.equal(svg.height, "22");
    assert.equal(svg.viewBox, "0 0 24 24");
  });
});
