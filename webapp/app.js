// @ts-check

import { ApiError } from "./src/api/client.js";
import { reportError } from "./src/api/error.js";
import { getForm } from "./src/api/form.js";
import { IS_DEV } from "./src/config.js";
import { initLang } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { mountForm } from "./src/mount-form.js";
import { createNavStack } from "./src/nav.js";
import { enableEdgeSwipe } from "./src/nav-swipe.js";
import { createSkeleton } from "./src/ui/components/ios-skeleton.js";
import { assemblePhone } from "./src/utils/phone.js";

// 0. Global error reporting
window.addEventListener("error", (e) => {
  const err = e.error;
  const message = err?.message ?? e.message ?? "Unknown error";
  const stack = err?.stack ?? null;
  console.error("[webapp] Uncaught error:", message);
  reportError(message, stack);
});
window.addEventListener("unhandledrejection", (e) => {
  const reason = e.reason;
  const message = reason?.message ?? String(reason);
  const stack = reason?.stack ?? null;
  console.error("[webapp] Unhandled rejection:", message);
  reportError(message, stack);
});

/** Empty form data for create mode (no API fetch needed). */
const EMPTY_FORM = /** @type {import("./src/api/form.js").FormDataResponse} */ ({
  name: null,
  city: null,
  age: null,
  height: null,
  weight: null,
  children_count: null,
  cesarean_count: null,
  blood_type: null,
  phones: [],
});

const tg = globalThis.Telegram?.WebApp;

// 1. Telegram lifecycle — immediately, before any async
if (tg) {
  tg.ready();
  tg.expand();
  if (tg.isVersionAtLeast("7.7")) tg.disableVerticalSwipes();
}

// 2. Init language
initLang();

// 3. Set theme
function onThemeChanged() {
  document.documentElement.dataset.theme = tg.colorScheme;
}
if (tg) {
  onThemeChanged();
  tg.onEvent("themeChanged", onThemeChanged); // Permanent: page destroyed on Mini App close
}

// 4. Create nav stack
const appEl = /** @type {HTMLElement} */ (document.getElementById("app"));
const navContainer = document.createElement("div");
navContainer.className = "ios-nav";
appEl.appendChild(navContainer);

const nav = createNavStack(navContainer);
const _swipe = enableEdgeSwipe(navContainer, () => nav.pop());

// 5. Parse URL params
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;
const mode = params.get("mode");
const prefillPhone = params.get("phone") || "";
const prefillCountry = params.get("country") || "UZ";

// 6. Boot — create mode, embedded data, or API fetch
const embeddedEl = document.getElementById("__DATA__");
/** @type {import("./src/api/form.js").FormDataResponse | null} */
let embeddedData = null;
if (embeddedEl) {
  try {
    embeddedData = JSON.parse(embeddedEl.textContent ?? "");
  } catch {
    embeddedData = null;
  }
}

if (mode === "create" || (!contactId && !IS_DEV)) {
  const formData = prefillPhone
    ? {
        ...EMPTY_FORM,
        phones: [{
          id: -1,
          phone: assemblePhone(prefillCountry, prefillPhone),
          country_code: prefillCountry,
          is_primary: true,
          has_telegram: false,
          telegram_username: null,
          has_whatsapp: false,
        }],
      }
    : EMPTY_FORM;
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "create" }, formData);
} else if (embeddedData && contactId) {
  mountForm({ tg, nav, navContainer, contactId, mode: "edit" }, embeddedData);
} else if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "edit" }, MOCK_CONTACT);
}

// --- Loading + error ---

/**
 * Fetch form data from API, then mount form or show error.
 * Skeleton shown directly in navContainer (outside nav stack).
 * @param {number} id
 */
async function loadAndMount(id) {
  const skeleton = createSkeleton();
  navContainer.appendChild(skeleton.el);

  try {
    const data = await getForm(id);
    skeleton.destroy();
    mountForm({ tg, nav, navContainer, contactId: id, mode: "edit" }, data);
  } catch (err) {
    skeleton.destroy();
    handleLoadError(err, id);
  }
}

/**
 * Handle load errors: auth/access → alert+close, network → retry screen.
 * @param {unknown} err
 * @param {number} id
 */
function handleLoadError(err, id) {
  if (err instanceof ApiError && err.status === 401) {
    tg?.showAlert("Session expired");
    tg?.close();
    return;
  }
  if (err instanceof ApiError && (err.status === 403 || err.status === 404)) {
    tg?.showAlert(err.detail);
    tg?.close();
    return;
  }
  showLoadError(id);
}

/**
 * Push load error screen with retry onto nav stack.
 * @param {number} id
 */
async function showLoadError(id) {
  const { createLoadError } = await import("./src/ui/screens/load-error.js");
  nav.push("error", (screenEl) => {
    const errorScreen = createLoadError(() => {
      nav.popToRoot();
      loadAndMount(id);
    });
    screenEl.appendChild(errorScreen.el);
    return { destroy: () => errorScreen.destroy() };
  });
}
