// @ts-check
import { createPhoneManager } from "../../phone-manager.js";
import { createPhoneList } from "../components/phone-list.js";
import { createPhoneSheet } from "../components/phone-sheet.js";

/**
 * @typedef {import("../components/phone-list.js").PhoneData} PhoneData
 */

/**
 * Create the phone section: list + manager + sheet orchestration.
 * Dispatches "change" event (bubbles) on any phone mutation for dirty tracking.
 *
 * @param {PhoneData[]} initialPhones
 * @returns {{ el: HTMLElement, isDirty: () => boolean, getPayload: () => import("../../phone-manager.js").PhonePayload[], destroy: () => void }}
 */
export function createPhoneSection(initialPhones) {
  const manager = createPhoneManager(initialPhones);
  /** @type {Array<{ destroy: () => void }>} */
  const cleanups = [];

  const phoneList = createPhoneList(manager.getPhones(), {
    onPhoneTap(phone) {
      openSheet(phone, "edit");
    },
    onAddTap() {
      openSheet(undefined, "add");
    },
  });
  cleanups.push(phoneList);

  const container = phoneList.el;

  /** @type {ReturnType<typeof createPhoneSheet> | null} */
  let currentSheet = null;

  function sync() {
    phoneList.rerender(manager.getPhones());
    container.dispatchEvent(new Event("change", { bubbles: true }));
  }

  /**
   * @param {PhoneData | undefined} phone
   * @param {"edit" | "add"} mode
   */
  function openSheet(phone, mode) {
    closeSheet();

    const isEdit = mode === "edit";
    const sheet = createPhoneSheet(
      {
        phone,
        mode,
        canDelete: isEdit && phone ? manager.canDelete(phone.id) : undefined,
        canMakePrimary: isEdit && phone ? !phone.is_primary : undefined,
      },
      {
        onSave(data) {
          manager.update(data.id, data);
          sync();
        },
        onStar(data) {
          manager.update(data.id, data);
          manager.makePrimary(data.id);
          sync();
        },
        onDelete(id) {
          manager.remove(id);
          sync();
        },
        onAdd(data) {
          manager.add(data);
          sync();
        },
        onClose() {
          closeSheet();
        },
      },
    );

    currentSheet = sheet;
    document.body.appendChild(sheet.overlay);
    document.body.appendChild(sheet.el);
    requestAnimationFrame(() => sheet.open());
  }

  function closeSheet() {
    if (!currentSheet) return;
    currentSheet.destroy();
    currentSheet.el.remove();
    currentSheet.overlay.remove();
    currentSheet = null;
  }

  return {
    el: container,
    isDirty() {
      return manager.isDirty();
    },
    getPayload() {
      return manager.getPayload();
    },
    destroy() {
      closeSheet();
      for (const c of cleanups) c.destroy();
    },
  };
}
