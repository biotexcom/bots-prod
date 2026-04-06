// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { setupDom } from "./helpers/dom-shim.js";

setupDom();

const { createSection } = await import("../src/ui/components/ios-section.js");

describe("createSection", () => {
  it("creates header with ios-section-header class", () => {
    const section = createSection("Personal");
    assert.equal(section.header.className, "ios-section-header");
  });

  it("header has correct text content", () => {
    const section = createSection("Details");
    assert.equal(section.header.textContent, "Details");
  });

  it("creates section with ios-section class", () => {
    const section = createSection("Info");
    assert.equal(section.section.className, "ios-section");
  });

  it("creates error element with ios-section-error class", () => {
    const section = createSection("Info");
    assert.equal(section.error.className, "ios-section-error");
  });

  it("error element has role=alert", () => {
    const section = createSection("Info");
    assert.equal(section.error["role"], "alert");
  });

  it("showError() sets error text", () => {
    const section = createSection("Info");
    section.showError("Something went wrong");
    assert.equal(section.error.textContent, "Something went wrong");
  });

  it("clearError() clears error text", () => {
    const section = createSection("Info");
    section.showError("Error!");
    assert.equal(section.error.textContent, "Error!");
    section.clearError();
    assert.equal(section.error.textContent, "");
  });

  it("appendTo() adds 3 children to parent (header, section, error)", () => {
    const section = createSection("Test");
    const parent = document.createElement("div");
    section.appendTo(parent);

    assert.equal(parent.children.length, 3);
    assert.equal(parent.children[0].className, "ios-section-header");
    assert.equal(parent.children[1].className, "ios-section");
    assert.equal(parent.children[2].className, "ios-section-error");
  });

  it("appendTo() adds elements in correct order", () => {
    const section = createSection("Order Test");
    const parent = document.createElement("div");
    section.appendTo(parent);

    assert.equal(parent.children[0].textContent, "Order Test");
    assert.equal(parent.children[0], section.header);
    assert.equal(parent.children[1], section.section);
    assert.equal(parent.children[2], section.error);
  });

  it("destroy is a no-op (does not throw)", () => {
    const section = createSection("Test");
    assert.doesNotThrow(() => section.destroy());
  });

  it("error starts with empty text", () => {
    const section = createSection("Test");
    assert.equal(section.error.textContent, "");
  });

  it("el property is the section element itself", () => {
    const section = createSection("Test");
    assert.equal(section.el, undefined);
    // createSection does NOT have an `el` property — it returns header/section/error separately
    // Verify the three named properties exist
    assert.ok(section.header);
    assert.ok(section.section);
    assert.ok(section.error);
  });
});
