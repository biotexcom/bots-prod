// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { setupDom } from "./helpers/dom-shim.js";

setupDom();

const { createInputCell } = await import("../src/ui/components/ios-input-cell.js");

describe("createInputCell", () => {
  it("creates cell with ios-cell and ios-cell--input classes", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.ok(cell.el.className.includes("ios-cell"));
    assert.ok(cell.el.className.includes("ios-cell--input"));
  });

  it("adds has-icon class when icon provided", () => {
    const icon = document.createElement("span");
    const cell = createInputCell({ label: "Name", name: "name", icon });
    assert.ok(cell.el.className.includes("ios-cell--has-icon"));
  });

  it("does not add has-icon class when no icon", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.ok(!cell.el.className.includes("ios-cell--has-icon"));
  });

  it("creates label element with correct text and for attribute", () => {
    const cell = createInputCell({ label: "Full Name", name: "full_name" });
    // Label is child after potential icon
    const label = cell.el.children[0];
    assert.equal(label.tagName, "LABEL");
    assert.equal(label.className, "ios-cell__label");
    assert.equal(label.textContent, "Full Name");
    assert.equal(label["for"], "full_name");
  });

  it("creates input with correct id and name", () => {
    const cell = createInputCell({ label: "Age", name: "age" });
    assert.equal(cell.input.id, "age");
    assert.equal(cell.input.name, "age");
  });

  it("input has ios-cell__input class", () => {
    const cell = createInputCell({ label: "Age", name: "age" });
    assert.equal(cell.input.className, "ios-cell__input");
  });

  it("input type is text", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.equal(cell.input.type, "text");
  });

  it("sets default em dash placeholder when no placeholder provided", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.equal(cell.input.placeholder, "\u2014");
  });

  it("sets custom placeholder when provided", () => {
    const cell = createInputCell({ label: "Name", name: "name", placeholder: "Enter name" });
    assert.equal(cell.input.placeholder, "Enter name");
  });

  it("sets initial value when provided", () => {
    const cell = createInputCell({ label: "Age", name: "age", value: "25" });
    assert.equal(cell.input.value, "25");
  });

  it("converts numeric value to string", () => {
    const cell = createInputCell({ label: "Age", name: "age", value: 25 });
    assert.equal(cell.input.value, "25");
  });

  it("does not set value when null", () => {
    const cell = createInputCell({ label: "Age", name: "age", value: null });
    assert.equal(cell.input.value, "");
  });

  it("does not set value when undefined", () => {
    const cell = createInputCell({ label: "Age", name: "age" });
    assert.equal(cell.input.value, "");
  });

  it("aria-invalid is initially false", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.equal(cell.input["aria-invalid"], "false");
  });

  it("sets inputmode attribute when provided", () => {
    const cell = createInputCell({ label: "Age", name: "age", inputmode: "numeric" });
    assert.equal(cell.input["inputmode"], "numeric");
  });

  it("does not set inputmode when not provided", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    // getAttribute returns the property value; inputmode was never set
    assert.equal(cell.input.inputmode, undefined);
  });

  it("sets enterkeyhint attribute when provided", () => {
    const cell = createInputCell({ label: "Name", name: "name", enterkeyhint: "next" });
    assert.equal(cell.input["enterkeyhint"], "next");
  });

  it("sets autocomplete attribute when provided", () => {
    const cell = createInputCell({ label: "Name", name: "name", autocomplete: "given-name" });
    assert.equal(cell.input["autocomplete"], "given-name");
  });

  it("destroy is a no-op (does not throw)", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    assert.doesNotThrow(() => cell.destroy());
  });

  it("input is appended as last child of cell", () => {
    const cell = createInputCell({ label: "Name", name: "name" });
    const lastChild = cell.el.children[cell.el.children.length - 1];
    assert.equal(lastChild.className, "ios-cell__input");
  });
});
