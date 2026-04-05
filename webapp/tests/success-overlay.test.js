// @ts-check
import assert from "node:assert/strict";
import { describe, it, mock } from "node:test";

globalThis.document = /** @type {any} */ ({
  createElement(tag) {
    return {
      tagName: tag.toUpperCase(),
      className: "",
      textContent: "",
      children: [],
      style: {},
      appendChild(child) {
        this.children.push(child);
      },
      append(...items) {
        this.children.push(...items);
      },
      remove() {},
    };
  },
});

globalThis.Telegram = undefined;

const { createSuccessOverlay } = await import("../src/ui/screens/success-overlay.js");

describe("createSuccessOverlay", () => {
  it("creates element with check icon and success text", () => {
    const overlay = createSuccessOverlay(() => {});

    assert.ok(overlay.el);
    assert.equal(overlay.el.className, "ios-success-overlay");
    assert.equal(overlay.el.children.length, 2);
    assert.equal(overlay.el.children[0].className, "ios-success-overlay__icon");
    assert.equal(overlay.el.children[0].textContent, "\u2713");
    assert.equal(overlay.el.children[1].className, "ios-success-overlay__text");
  });

  it("calls onDone after 500ms", async () => {
    const onDone = mock.fn();
    createSuccessOverlay(onDone);

    assert.equal(onDone.mock.callCount(), 0);
    await new Promise((r) => setTimeout(r, 600));
    assert.equal(onDone.mock.callCount(), 1);
  });

  it("destroy clears timer", async () => {
    const onDone = mock.fn();
    const overlay = createSuccessOverlay(onDone);
    overlay.destroy();

    await new Promise((r) => setTimeout(r, 600));
    assert.equal(onDone.mock.callCount(), 0);
  });
});
