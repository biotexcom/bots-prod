// @ts-check

import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { setupDom } from "./helpers/dom-shim.js";

/**
 * Extract embedded data from #__DATA__ script tag.
 * Mirrors the logic in app.js boot section.
 * @returns {object | null}
 */
function parseEmbeddedData() {
  const el = document.getElementById("__DATA__");
  if (!el) return null;
  try {
    return JSON.parse(el.textContent ?? "");
  } catch {
    return null;
  }
}

describe("parseEmbeddedData", () => {
  test("returns parsed object when #__DATA__ has valid JSON", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = '{"name":"Test","city":"tashkent","age":25,"phones":[]}';
    document.body.appendChild(script);

    const result = parseEmbeddedData();
    assert.deepEqual(result, {
      name: "Test",
      city: "tashkent",
      age: 25,
      phones: [],
    });
  });

  test("returns null when #__DATA__ element is missing", () => {
    setupDom();
    assert.equal(parseEmbeddedData(), null);
  });

  test("returns null when #__DATA__ has invalid JSON", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = "not valid json";
    document.body.appendChild(script);

    assert.equal(parseEmbeddedData(), null);
  });

  test("returns null when #__DATA__ has empty textContent", () => {
    setupDom();
    const script = document.createElement("script");
    script.id = "__DATA__";
    script.textContent = "";
    document.body.appendChild(script);

    assert.equal(parseEmbeddedData(), null);
  });
});
