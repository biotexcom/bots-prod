// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";
import { setupDom, setupTelegram } from "./helpers/dom-shim.js";

setupDom();
setupTelegram();

const { createCell } = await import("../src/ui/components/ios-cell.js");

describe("createCell", () => {
  beforeEach(() => {
    // Reset is not strictly needed here but keeps tests independent
  });

  it("creates a div for static cells (no onClick, no chevron)", () => {
    const cell = createCell({ label: "Name" });
    assert.equal(cell.el.tagName, "DIV");
  });

  it("creates a button for clickable cells", () => {
    const cell = createCell({ label: "City", onClick: () => {} });
    assert.equal(cell.el.tagName, "BUTTON");
  });

  it("creates a button when chevron is true", () => {
    const cell = createCell({ label: "City", chevron: true });
    assert.equal(cell.el.tagName, "BUTTON");
  });

  it("sets ios-cell className", () => {
    const cell = createCell({ label: "Test" });
    assert.ok(cell.el.className.includes("ios-cell"));
  });

  it("adds variant class when provided", () => {
    const cell = createCell({ label: "Test", variant: "static" });
    assert.ok(cell.el.className.includes("ios-cell--static"));
  });

  it("adds action variant class", () => {
    const cell = createCell({ label: "Delete", variant: "action", onClick: () => {} });
    assert.ok(cell.el.className.includes("ios-cell--action"));
  });

  it("adds has-icon class when icon is provided", () => {
    const icon = document.createElement("span");
    const cell = createCell({ label: "Name", icon });
    assert.ok(cell.el.className.includes("ios-cell--has-icon"));
  });

  it("does not add has-icon class when no icon", () => {
    const cell = createCell({ label: "Name" });
    assert.ok(!cell.el.className.includes("ios-cell--has-icon"));
  });

  it("appends icon element as first child", () => {
    const icon = document.createElement("span");
    icon.className = "my-icon";
    const cell = createCell({ label: "Name", icon });
    assert.equal(cell.el.children[0].className, "my-icon");
  });

  it("adds label span with correct text", () => {
    const cell = createCell({ label: "Full Name" });
    const label = cell.el.children[0];
    assert.equal(label.className, "ios-cell__label");
    assert.equal(label.textContent, "Full Name");
  });

  it("adds value span with provided value", () => {
    const cell = createCell({ label: "City", value: "Tashkent" });
    const value = cell.el.children[1];
    assert.equal(value.className, "ios-cell__value");
    assert.equal(value.textContent, "Tashkent");
  });

  it("adds empty value span when no value provided", () => {
    const cell = createCell({ label: "City" });
    const value = cell.el.children[1];
    assert.equal(value.className, "ios-cell__value");
    assert.equal(value.textContent, "");
  });

  it("adds chevron span when chevron=true", () => {
    const cell = createCell({ label: "City", chevron: true });
    const lastChild = cell.el.children[cell.el.children.length - 1];
    assert.equal(lastChild.className, "ios-cell__chevron");
    assert.equal(lastChild["aria-hidden"], "true");
  });

  it("does not add chevron span when chevron=false", () => {
    const cell = createCell({ label: "City", chevron: false });
    const children = cell.el.children;
    for (const child of children) {
      assert.notEqual(child.className, "ios-cell__chevron");
    }
  });

  it("setValue() updates value text", () => {
    const cell = createCell({ label: "City", value: "Old" });
    cell.setValue("New");
    const value = cell.el.children[1];
    assert.equal(value.textContent, "New");
  });

  it("onClick fires callback on click event", () => {
    const handler = mock.fn();
    const cell = createCell({ label: "Action", onClick: handler });
    cell.el.dispatchEvent({ type: "click" });
    assert.equal(handler.mock.callCount(), 1);
  });

  it("destroy() aborts controller — click no longer fires", () => {
    const handler = mock.fn();
    const cell = createCell({ label: "Action", onClick: handler });

    cell.destroy();

    // After destroy, the listener should be removed via AbortController
    // In our shim, signal abort removes the listener entry
    cell.el.dispatchEvent({ type: "click" });
    assert.equal(handler.mock.callCount(), 0);
  });
});
