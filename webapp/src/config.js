// webapp/src/config.js
// @ts-check

const tg = globalThis.Telegram?.WebApp;

/** @type {boolean} */
export const IS_DEV =
  !tg || tg.platform === "unknown" || globalThis.location?.hostname === "localhost";

/** @type {string} */
export const API_URL = IS_DEV ? "http://localhost:8000/api/webapp" : "/api/webapp";
