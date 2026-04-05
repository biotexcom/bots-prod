// @ts-check

import { ApiError } from "./src/api/client.js";
import { getForm, updateForm } from "./src/api/form.js";
import { IS_DEV } from "./src/config.js";
import { getLang, initLang, TEXTS } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { createSkeleton } from "./src/ui/components/skeleton.js";
import { createToast } from "./src/ui/components/toast.js";
import { createEditScreen } from "./src/ui/screens/edit.js";
import { createLoadError } from "./src/ui/screens/load-error.js";
import { createSuccessOverlay } from "./src/ui/screens/success-overlay.js";

const tg = globalThis.Telegram?.WebApp;

// 1. Telegram lifecycle — immediately, before any async
if (tg) {
  tg.ready();
  tg.expand();
  if (tg.isVersionAtLeast("7.7")) {
    tg.disableVerticalSwipes();
  }
}

initLang();

const app = /** @type {HTMLElement} */ (document.getElementById("app"));

// 2. Parse contact_id from URL query params
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;

// 3. Boot
if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm(MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
}

// --- State management ---

/** @type {(() => void) | null} */
let currentCleanup = null;

/** Remove current screen and cleanup listeners. */
function clear() {
  currentCleanup?.();
  currentCleanup = null;
  app.textContent = "";
}

// --- Loading + error ---

/**
 * Fetch form data from API, then mount form or show error.
 * @param {number} id
 */
async function loadAndMount(id) {
  clear();
  const skeleton = createSkeleton();
  app.appendChild(skeleton.el);

  try {
    const data = await getForm(id);
    skeleton.destroy();
    mountForm(data);
  } catch (err) {
    skeleton.destroy();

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

    clear();
    const errorScreen = createLoadError(() => loadAndMount(id));
    app.appendChild(errorScreen.el);

    // BackButton closes Mini App on error screen
    const onErrorBack = () => tg?.close();
    showBackButton(onErrorBack);

    currentCleanup = () => {
      errorScreen.destroy();
      if (tg) {
        tg.BackButton.offClick(onErrorBack);
        tg.BackButton.hide();
      }
    };
  }
}

// --- Form screen ---

/**
 * Mount the edit form with MainButton + BackButton wiring.
 * @param {import("./src/api/form.js").FormDataResponse} data
 */
function mountForm(data) {
  clear();
  const controller = new AbortController();
  const screen = createEditScreen(data);
  app.appendChild(screen.el);

  // Phones passthrough — strip `id` for PhoneInput schema
  const phonesPayload = data.phones.map((p) => ({
    phone: p.phone,
    country_code: p.country_code,
    is_primary: p.is_primary,
    has_telegram: p.has_telegram,
    telegram_username: p.telegram_username,
    has_whatsapp: p.has_whatsapp,
  }));

  // --- MainButton: hidden until dirty ---
  const lang = getLang();

  function onMainButtonClick() {
    if (!screen.validate()) return;
    save();
  }

  if (tg) {
    tg.MainButton.setParams({
      text: TEXTS.main_button[lang],
      is_visible: false,
    });
    tg.MainButton.onClick(onMainButtonClick);
  }

  // Dirty tracking via event delegation
  function checkDirty() {
    if (!tg) return;
    if (screen.isDirty()) {
      tg.MainButton.show();
    } else {
      tg.MainButton.hide();
    }
  }

  screen.el.addEventListener("input", checkDirty, { signal: controller.signal });
  screen.el.addEventListener("change", checkDirty, { signal: controller.signal });

  // --- BackButton: close Mini App ---
  const onBack = () => tg?.close();
  showBackButton(onBack);

  // --- Save flow ---
  /** @type {ReturnType<typeof createSuccessOverlay> | null} */
  let activeOverlay = null;
  /** @type {ReturnType<typeof createToast> | null} */
  let activeToast = null;

  async function save() {
    screen.setDisabled(true);
    if (tg) {
      tg.MainButton.showProgress(false);
      tg.BackButton.hide();
    }

    const payload = { ...screen.getFormData(), phones: phonesPayload };

    try {
      await updateForm(contactId, payload);
      tg?.HapticFeedback?.notificationOccurred("success");

      activeOverlay = createSuccessOverlay(() => tg?.close());
      document.body.appendChild(activeOverlay.el);
    } catch {
      screen.setDisabled(false);
      if (tg) {
        tg.MainButton.hideProgress();
        tg.MainButton.show();
        tg.BackButton.show();
      }
      activeToast?.destroy();
      activeToast = createToast(TEXTS.save_error[lang]);
      document.body.appendChild(activeToast.el);
    }
  }

  // --- Cleanup ---
  currentCleanup = () => {
    controller.abort();
    screen.destroy();
    activeOverlay?.destroy();
    activeToast?.destroy();
    if (tg) {
      tg.MainButton.offClick(onMainButtonClick);
      tg.MainButton.hide();
      tg.BackButton.offClick(onBack);
      tg.BackButton.hide();
    }
  };
}

// --- SDK helpers ---

/**
 * Show BackButton with handler. Caller must clean up via clear().
 * @param {() => void} handler
 */
function showBackButton(handler) {
  if (!tg) return;
  tg.BackButton.show();
  tg.BackButton.onClick(handler);
}
