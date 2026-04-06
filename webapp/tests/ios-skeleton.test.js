// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { findAllByClass, setupDom } from "./helpers/dom-shim.js";

setupDom();

const { createSkeleton } = await import("../src/ui/components/ios-skeleton.js");

describe("createSkeleton", () => {
  it("creates container with scroll-container class", () => {
    const skeleton = createSkeleton();
    assert.equal(skeleton.el.className, "scroll-container");
  });

  it("has 3 section children", () => {
    const skeleton = createSkeleton();
    assert.equal(skeleton.el.children.length, 3);
  });

  it("each section has ios-section class", () => {
    const skeleton = createSkeleton();
    for (const child of skeleton.el.children) {
      assert.equal(child.className, "ios-section");
    }
  });

  it("first section has 4 rows", () => {
    const skeleton = createSkeleton();
    assert.equal(skeleton.el.children[0].children.length, 4);
  });

  it("second section has 4 rows", () => {
    const skeleton = createSkeleton();
    assert.equal(skeleton.el.children[1].children.length, 4);
  });

  it("third section has 2 rows", () => {
    const skeleton = createSkeleton();
    assert.equal(skeleton.el.children[2].children.length, 2);
  });

  it("rows have ios-cell class", () => {
    const skeleton = createSkeleton();
    const firstRow = skeleton.el.children[0].children[0];
    assert.ok(firstRow.className.includes("ios-cell"));
  });

  it("contains skeleton shimmer elements", () => {
    const skeleton = createSkeleton();
    const skeletonEls = findAllByClass(skeleton.el, "ios-skeleton");
    // Each row has 3 skeleton elements (icon circle + label + value) minus circle has separate class
    assert.ok(skeletonEls.length > 0, "Should have skeleton shimmer elements");
  });

  it("has circle skeleton elements for icons", () => {
    const skeleton = createSkeleton();
    const circles = findAllByClass(skeleton.el, "ios-skeleton--circle");
    // 10 rows total (4+4+2), each has one circle
    assert.equal(circles.length, 10);
  });

  it("destroy() removes the element (calls remove)", () => {
    const skeleton = createSkeleton();
    // remove() is a no-op in our shim, but we verify it exists and can be called
    assert.doesNotThrow(() => skeleton.destroy());
  });

  it("returns el and destroy properties", () => {
    const skeleton = createSkeleton();
    assert.ok(skeleton.el);
    assert.equal(typeof skeleton.destroy, "function");
  });
});
