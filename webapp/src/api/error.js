// @ts-check

import { IS_DEV } from "../config.js";
import { apiCall } from "./client.js";

/** @type {string | null} */
let _lastMessage = null;

/** @type {number} */
let _lastTime = 0;

const _DEDUP_MS = 5_000;

/** @type {number} */
const _contactId =
  Number(new URLSearchParams(globalThis.location?.search ?? "").get("contact_id")) || 0;

/**
 * Report a frontend error to the backend. Fire-and-forget.
 * Deduplicates: skips if same message within 5 seconds.
 * @param {string} message
 * @param {string | null} [stack]
 */
export function reportError(message, stack = null) {
  const now = Date.now();
  if (message === _lastMessage && now - _lastTime < _DEDUP_MS) return;

  _lastMessage = message;
  _lastTime = now;

  void apiCall("/error", {
    method: "POST",
    body: JSON.stringify({
      message: message.slice(0, 2000),
      stack: stack ? stack.slice(0, 10000) : null,
      url: globalThis.location?.href ?? null,
      contact_id: _contactId || null,
    }),
  }).catch((err) => {
    if (IS_DEV) console.warn("[reportError] failed:", err);
  });
}

/** Reset dedup state — test only. */
export function _resetForTest() {
  _lastMessage = null;
  _lastTime = 0;
}
