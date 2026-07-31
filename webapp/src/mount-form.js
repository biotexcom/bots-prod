// @ts-check

import { ApiError } from "./api/client.js";
import { createContact, updateForm } from "./api/form.js";
import { getLang, PHONE_ERRORS, SAVE_REFUSALS, TEXTS } from "./i18n.js";
import { createEditScreen } from "./ui/screens/edit.js";

/**
 * Mount the edit/create form as root nav screen with MainButton + BackButton wiring.
 * @param {object} deps
 * @param {typeof globalThis.Telegram.WebApp | undefined} deps.tg
 * @param {import("./nav.js").NavStack} deps.nav
 * @param {HTMLElement} deps.navContainer
 * @param {number} deps.contactId
 * @param {"edit" | "create"} [deps.mode]
 * @param {import("./api/form.js").FormDataResponse} data
 */
export function mountForm(deps, data) {
  const { tg, nav, navContainer, contactId, mode = "edit" } = deps;
  const isCreate = mode === "create";
  const lang = getLang();
  /** @type {{ el: HTMLElement, destroy: () => void } | null} */
  let activeOverlay = null;
  /** @type {{ destroy: () => void } | null} */
  let activeToast = null;

  nav.push("main", (screenEl) => {
    const screen = createEditScreen(data, {
      nav,
      mode,
      onSave() {
        if (!screen.validate()) return;
        save();
      },
      async onPhoneTap(phone) {
        tg?.MainButton.hide();
        const { pushPhoneEdit } = await import("./ui/screens/phone-edit.js");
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
      async onPhoneAdd() {
        tg?.MainButton.hide();
        const { pushPhoneEdit } = await import("./ui/screens/phone-edit.js");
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
      const mainBtnText = isCreate ? TEXTS.create_button[lang] : TEXTS.main_button[lang];
      tg.MainButton.setParams({ text: mainBtnText, is_visible: false });
      tg.MainButton.onClick(onMainButtonClick);
    }

    function checkDirty() {
      const dirty = screen.isDirty();
      screen.saveBtn.disabled = !dirty;
      if (!tg) return;
      if (dirty) tg.MainButton.show();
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
          // Re-show MainButton if form is dirty
          if (tg && screen.isDirty()) tg.MainButton.show();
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
        if (isCreate) {
          await createContact(screen.getFormData());
        } else {
          await updateForm(contactId, screen.getFormData());
        }
        tg?.HapticFeedback?.notificationOccurred("success");
        const { createSuccessOverlay } = await import("./ui/screens/success-overlay.js");
        activeOverlay = createSuccessOverlay(() => tg?.close());
        document.body.appendChild(activeOverlay.el);
      } catch (err) {
        screen.setDisabled(false);
        if (tg) {
          tg.MainButton.hideProgress();
          tg.MainButton.show();
          tg.BackButton.show();
        }
        activeToast?.destroy();
        const { createToast } = await import("./ui/components/ios-toast.js");
        // A 422 carries a phone-validation code in `detail`; surface the
        // specific bilingual reason instead of the generic "save failed".
        let message = TEXTS.save_error[lang];
        if (err instanceof ApiError && err.status === 422) {
          message = PHONE_ERRORS[err.detail]?.[lang] ?? err.detail ?? message;
        }
        // A 409 means the save refused to touch her — she is on a call, in the
        // program, held by another manager, or the numbers lead to two cards.
        if (err instanceof ApiError && err.status === 409) {
          message = SAVE_REFUSALS[err.detail]?.[lang] ?? message;
        }
        activeToast = createToast(message);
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
