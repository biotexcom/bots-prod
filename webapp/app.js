// @ts-check

import { ApiError } from "./src/api/client.js";
import { getForm, updateForm } from "./src/api/form.js";
import { IS_DEV } from "./src/config.js";
import { getLang, initLang, TEXTS } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { createNavStack, enableEdgeSwipe } from "./src/nav.js";
import { createSkeleton } from "./src/ui/components/ios-skeleton.js";
import { createToast } from "./src/ui/components/ios-toast.js";
import { createEditScreen } from "./src/ui/screens/edit.js";
import { createLoadError } from "./src/ui/screens/load-error.js";
import { pushPhoneEdit } from "./src/ui/screens/phone-edit.js";
import { createSuccessOverlay } from "./src/ui/screens/success-overlay.js";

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
  tg.onEvent("themeChanged", onThemeChanged);
}

// 4. Create nav stack
const appEl = /** @type {HTMLElement} */ (document.getElementById("app"));
const navContainer = document.createElement("div");
navContainer.className = "ios-nav";
appEl.appendChild(navContainer);

const nav = createNavStack(navContainer);
enableEdgeSwipe(navContainer, () => nav.pop());

// 5. Parse contact_id
const params = new URLSearchParams(globalThis.location?.search ?? "");
const contactId = Number(params.get("contact_id")) || 0;

// 6. Boot
if (contactId) {
  loadAndMount(contactId);
} else if (IS_DEV) {
  mountForm(MOCK_CONTACT);
} else {
  tg?.showAlert("Missing contact ID");
  tg?.close();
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
    mountForm(data);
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
function showLoadError(id) {
  nav.push("error", (screenEl) => {
    const errorScreen = createLoadError(() => {
      nav.popToRoot();
      loadAndMount(id);
    });
    screenEl.appendChild(errorScreen.el);
    return { destroy: () => errorScreen.destroy() };
  });
}

// --- Form screen ---

/**
 * Mount the edit form as root nav screen with MainButton + BackButton wiring.
 * @param {import("./src/api/form.js").FormDataResponse} data
 */
function mountForm(data) {
  const lang = getLang();
  /** @type {ReturnType<typeof createSuccessOverlay> | null} */
  let activeOverlay = null;
  /** @type {ReturnType<typeof createToast> | null} */
  let activeToast = null;

  nav.push("main", (screenEl) => {
    const screen = createEditScreen(data, {
      nav,
      onSave() {
        if (!screen.validate()) return;
        save();
      },
      onPhoneTap(phone) {
        pushPhoneEdit(nav, {
          phone,
          mode: "edit",
          canDelete: screen.phoneManager.canDelete(phone.id),
          canMakePrimary: !phone.is_primary,
          onSave(updated) {
            screen.phoneManager.update(updated.id, updated);
            if (updated.is_primary) screen.phoneManager.makePrimary(updated.id);
            screen.rerenderPhones();
            checkDirty();
          },
          onDelete(id) {
            screen.phoneManager.remove(id);
            screen.rerenderPhones();
            checkDirty();
          },
        });
      },
      onPhoneAdd() {
        pushPhoneEdit(nav, {
          mode: "add",
          onSave() {},
          onAdd(newPhone) {
            screen.phoneManager.add(newPhone);
            screen.rerenderPhones();
            checkDirty();
          },
        });
      },
    });

    screenEl.appendChild(screen.el);

    // --- MainButton: hidden until dirty ---
    /** @type {() => void} */
    const onMainButtonClick = () => {
      if (!screen.validate()) return;
      save();
    };

    if (tg) {
      tg.MainButton.setParams({ text: TEXTS.main_button[lang], is_visible: false });
      tg.MainButton.onClick(onMainButtonClick);
    }

    function checkDirty() {
      if (!tg) return;
      if (screen.isDirty()) tg.MainButton.show();
      else tg.MainButton.hide();
    }

    const ac = new AbortController();
    screenEl.addEventListener("input", checkDirty, { signal: ac.signal });
    screenEl.addEventListener("change", checkDirty, { signal: ac.signal });

    // --- BackButton: root screen → close app ---
    const onRootBack = () => tg?.close();
    showRootBackButton();

    /**
     * Show BackButton with close handler when at root depth.
     * Nav stack hides BackButton at depth 1 after pop; this re-shows it.
     */
    function showRootBackButton() {
      if (!tg) return;
      tg.BackButton.offClick(onRootBack);
      tg.BackButton.show();
      tg.BackButton.onClick(onRootBack);
    }

    // Observe nav container for screen removals (pop animation cleanup).
    // Catches ALL pop completions: phone-edit, pickers, country picker.
    // When a screen element is removed and we're back at root, re-show BackButton.
    const navObserver = new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.removedNodes.length > 0 && nav.depth === 1) {
          showRootBackButton();
          break;
        }
      }
    });
    navObserver.observe(navContainer, { childList: true });

    // --- Save flow ---
    async function save() {
      screen.setDisabled(true);
      if (tg) {
        tg.MainButton.showProgress(false);
        tg.BackButton.hide();
      }

      try {
        await updateForm(contactId, screen.getFormData());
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
      }
    }

    return {
      destroy() {
        navObserver.disconnect();
        ac.abort();
        screen.destroy();
        activeOverlay?.destroy();
        activeToast?.destroy();
        if (tg) {
          tg.MainButton.offClick(onMainButtonClick);
          tg.MainButton.hide();
          tg.BackButton.offClick(onRootBack);
          tg.BackButton.hide();
        }
      },
    };
  });
}
