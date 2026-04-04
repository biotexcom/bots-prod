// webapp/tests/form-state.test.js
// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { createDirtyTracker } from "../src/form-tracker.js";

describe("createDirtyTracker", () => {
  it("not dirty when values match initial", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Тест", age: "28" }), false);
  });

  it("dirty when a value changes", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Новое", age: "28" }), true);
  });

  it("not dirty when value changed back to original", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28" });
    assert.equal(tracker.isDirty({ name: "Тест", age: "28" }), false);
  });

  it("dirty when any field changes", () => {
    const tracker = createDirtyTracker({ name: "", age: "", city: "" });
    assert.equal(tracker.isDirty({ name: "", age: "25", city: "" }), true);
  });

  it("getChanges returns only changed fields", () => {
    const tracker = createDirtyTracker({ name: "Тест", age: "28", city: "Ташкент" });
    const changes = tracker.getChanges({ name: "Новое", age: "28", city: "Ташкент" });
    assert.deepEqual(changes, { name: "Новое" });
  });

  it("getChanges returns empty when no changes", () => {
    const tracker = createDirtyTracker({ name: "Тест" });
    const changes = tracker.getChanges({ name: "Тест" });
    assert.deepEqual(changes, {});
  });
});
