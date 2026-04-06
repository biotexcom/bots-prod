// @ts-check
import {
  BLOOD_TYPE_DISPLAY_UZ,
  BLOOD_TYPES,
  CITIES_RU,
  CITIES_UZ,
  getLang,
  LABELS,
} from "../../i18n.js";
import { pushPicker } from "../components/ios-picker.js";

/**
 * @param {string | null} value
 * @returns {string}
 */
export function displayCity(value) {
  if (!value) return "";
  const lang = getLang();
  if (lang === "uz") {
    const idx = CITIES_RU.indexOf(value);
    return idx >= 0 ? CITIES_UZ[idx] : value;
  }
  return value;
}

/**
 * @param {string | null} value
 * @returns {string}
 */
export function displayBloodType(value) {
  if (!value) return "";
  const lang = getLang();
  return lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[value] ?? value) : value;
}

/**
 * @typedef {{ setValue: (v: string) => void }} PickerCell
 */

/**
 * Create picker opener functions for detail fields.
 * @param {import("../../nav.js").NavStack} nav
 * @param {{ city: string, blood_type: string, children_count: string, cesarean_count: string }} currentValues
 * @param {{ cityCell: PickerCell, bloodCell: PickerCell, childrenCell: PickerCell, cesareanCell: PickerCell }} cells
 * @returns {{ openCityPicker: () => void, openBloodPicker: () => void, openChildrenPicker: () => void, openCesareanPicker: () => void }}
 */
export function createPickerOpeners(nav, currentValues, cells) {
  function openCityPicker() {
    const lang = getLang();
    const labels = lang === "uz" ? CITIES_UZ : CITIES_RU;
    pushPicker(nav, {
      title: LABELS.city[lang],
      items: CITIES_RU.map((val, i) => ({ value: val, label: labels[i] })),
      selected: currentValues.city,
      onSelect(value) {
        currentValues.city = value;
        cells.cityCell.setValue(lang === "uz" ? CITIES_UZ[CITIES_RU.indexOf(value)] : value);
      },
    });
  }

  function openBloodPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.blood_type[lang],
      items: BLOOD_TYPES.map((val) => ({
        value: val,
        label: lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[val] ?? val) : val,
      })),
      selected: currentValues.blood_type,
      onSelect(value) {
        currentValues.blood_type = value;
        cells.bloodCell.setValue(lang === "uz" ? (BLOOD_TYPE_DISPLAY_UZ[value] ?? value) : value);
      },
    });
  }

  function openChildrenPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.children_count[lang],
      items: Array.from({ length: 11 }, (_, i) => ({ value: String(i), label: String(i) })),
      selected: currentValues.children_count,
      onSelect(value) {
        currentValues.children_count = value;
        cells.childrenCell.setValue(value);
      },
    });
  }

  function openCesareanPicker() {
    const lang = getLang();
    pushPicker(nav, {
      title: LABELS.cesarean_count[lang],
      items: Array.from({ length: 6 }, (_, i) => ({ value: String(i), label: String(i) })),
      selected: currentValues.cesarean_count,
      onSelect(value) {
        currentValues.cesarean_count = value;
        cells.cesareanCell.setValue(value);
      },
    });
  }

  return { openCityPicker, openBloodPicker, openChildrenPicker, openCesareanPicker };
}
