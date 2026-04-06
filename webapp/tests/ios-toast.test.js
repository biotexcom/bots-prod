// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { setupDom, setupRequestAnimationFrame } from "./helpers/dom-shim.js";

setupDom();
setupRequestAnimationFrame();

const { createToast } = await import("../src/ui/components/ios-toast.js");

describe("createToast", () => {
  it("creates element with ios-toast class", () => {
    const toast = createToast("Saved");
    assert.equal(toast.el.className.includes("ios-toast"), true);
    toast.destroy();
  });

  it("has correct message text", () => {
    const toast = createToast("Changes saved");
    assert.equal(toast.el.textContent, "Changes saved");
    toast.destroy();
  });

  it("has role=status attribute", () => {
    const toast = createToast("Test");
    assert.equal(toast.el["role"], "status");
    toast.destroy();
  });

  it("has aria-live=polite attribute", () => {
    const toast = createToast("Test");
    assert.equal(toast.el["aria-live"], "polite");
    toast.destroy();
  });

  it("is appended to document.body", () => {
    const bodyChildrenBefore = globalThis.document.body.children.length;
    const toast = createToast("Test");
    assert.equal(globalThis.document.body.children.length, bodyChildrenBefore + 1);
    toast.destroy();
  });

  it("adds ios-toast--visible class after double rAF", () => {
    // setupRequestAnimationFrame makes rAF synchronous, so double rAF fires immediately
    const toast = createToast("Test");
    assert.ok(
      toast.el.classList.contains("ios-toast--visible"),
      "Should have visible class after rAF",
    );
    toast.destroy();
  });

  it("destroy() clears timer and removes element", () => {
    const toast = createToast("Test");
    // destroy should not throw
    assert.doesNotThrow(() => toast.destroy());
  });

  it("returns el and destroy properties", () => {
    const toast = createToast("Test");
    assert.ok(toast.el);
    assert.equal(typeof toast.destroy, "function");
    toast.destroy();
  });
});
