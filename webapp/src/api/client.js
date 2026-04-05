// @ts-check
import { API_URL } from "../config.js";

/** API error with HTTP status and detail message. */
export class ApiError extends Error {
  /**
   * @param {number} status
   * @param {string} detail
   */
  constructor(status, detail) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

/**
 * Authenticated API call with timeout.
 * @param {string} path — e.g. "/form/123"
 * @param {RequestInit} [options]
 * @returns {Promise<unknown>}
 */
export async function apiCall(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10_000);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(globalThis.Telegram?.WebApp?.initData
          ? { Authorization: `tma ${globalThis.Telegram.WebApp.initData}` }
          : {}),
        .../** @type {Record<string, string>} */ (options.headers ?? {}),
      },
    });

    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new ApiError(res.status, body.detail ?? `HTTP ${res.status}`);
    }

    return res.json();
  } finally {
    clearTimeout(timeout);
  }
}
