// @ts-check
import assert from "node:assert/strict";
import { describe, it, mock } from "node:test";
import { findByClass, setupDom } from "./helpers/dom-shim.js";

setupDom();

const { createNavbar } = await import("../src/ui/components/ios-navbar.js");

describe("createNavbar", () => {
  it("creates element with ios-navbar class", () => {
    const navbar = createNavbar({ title: "Edit" });
    assert.equal(navbar.el.className, "ios-navbar");
  });

  it("has title element with correct text", () => {
    const navbar = createNavbar({ title: "Phone" });
    const title = findByClass(navbar.el, "ios-navbar__title");
    assert.ok(title);
    assert.equal(title.textContent, "Phone");
  });

  it("has left button with default text Cancel", () => {
    const navbar = createNavbar({ title: "Test" });
    const leftBtn = findByClass(navbar.el, "ios-navbar__btn--left");
    assert.ok(leftBtn);
    assert.equal(leftBtn.textContent, "Cancel");
    assert.equal(leftBtn.type, "button");
  });

  it("has right button with default text Done", () => {
    const navbar = createNavbar({ title: "Test" });
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    assert.ok(rightBtn);
    assert.equal(rightBtn.textContent, "Done");
    assert.equal(rightBtn.type, "button");
  });

  it("uses custom left text", () => {
    const navbar = createNavbar({ title: "Test", leftText: "Back" });
    const leftBtn = findByClass(navbar.el, "ios-navbar__btn--left");
    assert.equal(leftBtn.textContent, "Back");
  });

  it("uses custom right text", () => {
    const navbar = createNavbar({ title: "Test", rightText: "Save" });
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    assert.equal(rightBtn.textContent, "Save");
  });

  it("left click handler fires on click", () => {
    const onLeft = mock.fn();
    const navbar = createNavbar({ title: "Test", onLeft });
    const leftBtn = findByClass(navbar.el, "ios-navbar__btn--left");
    leftBtn.dispatchEvent({ type: "click" });
    assert.equal(onLeft.mock.callCount(), 1);
  });

  it("right click handler fires on click", () => {
    const onRight = mock.fn();
    const navbar = createNavbar({ title: "Test", onRight });
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    rightBtn.dispatchEvent({ type: "click" });
    assert.equal(onRight.mock.callCount(), 1);
  });

  it("no error when click handlers not provided", () => {
    const navbar = createNavbar({ title: "Test" });
    const leftBtn = findByClass(navbar.el, "ios-navbar__btn--left");
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    // Should not throw — no listeners attached
    assert.doesNotThrow(() => leftBtn.dispatchEvent({ type: "click" }));
    assert.doesNotThrow(() => rightBtn.dispatchEvent({ type: "click" }));
  });

  it("setRightEnabled(false) disables right button", () => {
    const navbar = createNavbar({ title: "Test" });
    navbar.setRightEnabled(false);
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    assert.equal(rightBtn.disabled, true);
    assert.equal(rightBtn.style.opacity, "0.3");
  });

  it("setRightEnabled(true) enables right button", () => {
    const navbar = createNavbar({ title: "Test" });
    navbar.setRightEnabled(false);
    navbar.setRightEnabled(true);
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    assert.equal(rightBtn.disabled, false);
    assert.equal(rightBtn.style.opacity, "");
  });

  it("destroy() cleans up — click no longer fires", () => {
    const onLeft = mock.fn();
    const onRight = mock.fn();
    const navbar = createNavbar({ title: "Test", onLeft, onRight });

    navbar.destroy();

    const leftBtn = findByClass(navbar.el, "ios-navbar__btn--left");
    const rightBtn = findByClass(navbar.el, "ios-navbar__btn--right");
    leftBtn.dispatchEvent({ type: "click" });
    rightBtn.dispatchEvent({ type: "click" });
    assert.equal(onLeft.mock.callCount(), 0);
    assert.equal(onRight.mock.callCount(), 0);
  });

  it("has 3 children: left button, title, right button", () => {
    const navbar = createNavbar({ title: "Test" });
    assert.equal(navbar.el.children.length, 3);
    assert.ok(navbar.el.children[0].className.includes("ios-navbar__btn--left"));
    assert.ok(navbar.el.children[1].className.includes("ios-navbar__title"));
    assert.ok(navbar.el.children[2].className.includes("ios-navbar__btn--right"));
  });
});
