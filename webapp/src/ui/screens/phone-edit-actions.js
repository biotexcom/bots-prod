// @ts-check
import { t } from "../../i18n.js";
import { createCell } from "../components/ios-cell.js";

/**
 * Create action buttons for phone edit mode (Make Primary + Delete).
 * @param {{ canMakePrimary: boolean, canDelete: boolean, onMakePrimary?: () => void, onDelete?: () => void }} opts
 * @param {Array<{ destroy: () => void }>} components - push created components here for cleanup
 * @returns {{ primarySection: HTMLElement, deleteSection: HTMLElement }}
 */
export function createActionButtons(opts, components) {
  const { canMakePrimary, canDelete, onMakePrimary, onDelete } = opts;

  // "Make Primary" button — disabled when already primary
  const primaryBtn = document.createElement("div");
  primaryBtn.className = "ios-section";
  const primaryCell = createCell({
    label: t("Сделать основным", "Asosiy qilish"),
    variant: "centered",
    onClick: canMakePrimary ? onMakePrimary : undefined,
  });
  primaryCell.el.querySelector(".ios-cell__label")?.classList.add("ios-cell__label--tint");
  if (!canMakePrimary) {
    primaryCell.el.style.opacity = "0.3";
    primaryCell.el.style.pointerEvents = "none";
  }
  components.push(primaryCell);
  primaryBtn.appendChild(primaryCell.el);

  // "Delete" button — disabled when primary OR only phone
  const deleteBtn = document.createElement("div");
  deleteBtn.className = "ios-section";
  const deleteCell = createCell({
    label: t("Удалить телефон", "Telefonni o'chirish"),
    variant: "centered",
    onClick: canDelete ? onDelete : undefined,
  });
  deleteCell.el.querySelector(".ios-cell__label")?.classList.add("ios-cell__label--destructive");
  if (!canDelete) {
    deleteCell.el.style.opacity = "0.3";
    deleteCell.el.style.pointerEvents = "none";
  }
  components.push(deleteCell);
  deleteBtn.appendChild(deleteCell.el);

  return { primarySection: primaryBtn, deleteSection: deleteBtn };
}
