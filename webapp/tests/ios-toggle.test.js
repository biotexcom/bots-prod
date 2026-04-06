// @ts-check
import assert from "node:assert/strict";
import { beforeEach, describe, it, mock } from "node:test";
import { setupDom, setupTelegram } from "./helpers/dom-shim.js";

setupDom();
const tg = setupTelegram();

const { createToggle } = await import("../src/ui/components/ios-toggle.js");

describe("createToggle", () => {
  beforeEach(() => {
    tg.WebApp.HapticFeedback.impactOccurred.mock.resetCalls();
  });

  it("creates cell with ios-cell and ios-cell--static classes", () => {
    const toggle = createToggle({ label: "Telegram" });
    assert.ok(toggle.el.className.includes("ios-cell"));
    assert.ok(toggle.el.className.includes("ios-cell--static"));
  });

  it("has label text", () => {
    const toggle = createToggle({ label: "WhatsApp" });
    const labelEl = toggle.el.children[0];
    assert.equal(labelEl.className, "ios-cell__label");
    assert.equal(labelEl.textContent, "WhatsApp");
  });

  it("has toggle structure with input and track", () => {
    const toggle = createToggle({ label: "Test" });
    const toggleLabel = toggle.el.children[1];
    assert.equal(toggleLabel.className, "ios-toggle");
    // Input checkbox
    const input = toggleLabel.children[0];
    assert.equal(input.type, "checkbox");
    assert.equal(input.className, "ios-toggle__input");
    // Track
    const track = toggleLabel.children[1];
    assert.equal(track.className, "ios-toggle__track");
  });

  it("isChecked() returns false by default", () => {
    const toggle = createToggle({ label: "Test" });
    assert.equal(toggle.isChecked(), false);
  });

  it("isChecked() returns true when checked=true", () => {
    const toggle = createToggle({ label: "Test", checked: true });
    assert.equal(toggle.isChecked(), true);
  });

  it("setChecked() changes the state", () => {
    const toggle = createToggle({ label: "Test" });
    assert.equal(toggle.isChecked(), false);
    toggle.setChecked(true);
    assert.equal(toggle.isChecked(), true);
    toggle.setChecked(false);
    assert.equal(toggle.isChecked(), false);
  });

  it("onChange fires on input change event", () => {
    const handler = mock.fn();
    const toggle = createToggle({ label: "Test", onChange: handler });

    // Get the input element and dispatch change event
    const toggleLabel = toggle.el.children[1];
    const input = toggleLabel.children[0];
    input.checked = true;
    input.dispatchEvent({ type: "change" });

    assert.equal(handler.mock.callCount(), 1);
    assert.equal(handler.mock.calls[0].arguments[0], true);
  });

  it("onChange passes false when unchecked", () => {
    const handler = mock.fn();
    const toggle = createToggle({ label: "Test", checked: true, onChange: handler });

    const toggleLabel = toggle.el.children[1];
    const input = toggleLabel.children[0];
    input.checked = false;
    input.dispatchEvent({ type: "change" });

    assert.equal(handler.mock.callCount(), 1);
    assert.equal(handler.mock.calls[0].arguments[0], false);
  });

  it("triggers haptic feedback on change", () => {
    const toggle = createToggle({ label: "Test", onChange: () => {} });

    const toggleLabel = toggle.el.children[1];
    const input = toggleLabel.children[0];
    input.checked = true;
    input.dispatchEvent({ type: "change" });

    assert.equal(tg.WebApp.HapticFeedback.impactOccurred.mock.callCount(), 1);
    assert.equal(tg.WebApp.HapticFeedback.impactOccurred.mock.calls[0].arguments[0], "medium");
  });

  it("destroy() aborts controller — change no longer fires", () => {
    const handler = mock.fn();
    const toggle = createToggle({ label: "Test", onChange: handler });

    toggle.destroy();

    const toggleLabel = toggle.el.children[1];
    const input = toggleLabel.children[0];
    input.checked = true;
    input.dispatchEvent({ type: "change" });

    assert.equal(handler.mock.callCount(), 0);
  });

  it("works without onChange callback", () => {
    const toggle = createToggle({ label: "Test" });
    const toggleLabel = toggle.el.children[1];
    const input = toggleLabel.children[0];

    // Should not throw when dispatching change without onChange
    assert.doesNotThrow(() => {
      input.checked = true;
      input.dispatchEvent({ type: "change" });
    });
  });
});
