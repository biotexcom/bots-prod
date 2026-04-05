// @ts-check

/**
 * Icon definitions: SVG path + background color per field.
 * Icons are 18x18 white SVGs inside 29x29 colored squares.
 * Uses Heroicons-style paths (24x24 viewBox).
 *
 * @typedef {{ path: string, color: string, fill?: boolean, viewBox?: string, strokeWidth?: string }} IconDef
 */

/** @type {Record<string, IconDef>} */
export const ICONS = {
  name: {
    // Heroicons solid: user
    path: "M7.5 6.5C7.5 3.46 9.51 2 12 2s4.5 1.46 4.5 4.5S14.49 11 12 11 7.5 9.54 7.5 6.5ZM3 20c0-3.87 4.03-7 9-7s9 3.13 9 7v1H3v-1Z",
    color: "#007AFF",
    fill: true,
  },
  age: {
    // Heroicons solid: calendar-days
    path: "M6.75 2.25A.75.75 0 0 1 7.5 3v1.5h9V3a.75.75 0 0 1 1.5 0v1.5h.75a3 3 0 0 1 3 3v11.25a3 3 0 0 1-3 3H5.25a3 3 0 0 1-3-3V7.5a3 3 0 0 1 3-3H6V3a.75.75 0 0 1 .75-.75Zm13.5 9a1.5 1.5 0 0 0-1.5-1.5H5.25a1.5 1.5 0 0 0-1.5 1.5v7.5a1.5 1.5 0 0 0 1.5 1.5h13.5a1.5 1.5 0 0 0 1.5-1.5v-7.5Z",
    color: "#FF9500",
    fill: true,
  },
  height: {
    // Heroicons outline: arrows-up-down
    path: "M3 7.5 7.5 3m0 0L12 7.5M7.5 3v13.5m13.5 0L16.5 21m0 0L12 16.5m4.5 4.5V7.5",
    color: "#5856D6",
  },
  weight: {
    // Scale / balance
    path: "M12 3C8.5 3 5.5 4.6 5.5 6.5c0 .5.2 1 .5 1.4L2.5 18.5c-.3.7.1 1.5.9 1.5h17.2c.8 0 1.2-.8.9-1.5L18 7.9c.3-.4.5-.9.5-1.4C18.5 4.6 15.5 3 12 3Zm0 2c2.2 0 4 .9 4 2s-1.8 2-4 2-4-.9-4-2 1.8-2 4-2Z",
    color: "#AF52DE",
    fill: true,
  },
  city: {
    // Phosphor: map-pin (256x256)
    path: "M128,64a40,40,0,1,0,40,40A40,40,0,0,0,128,64Zm0,64a24,24,0,1,1,24-24A24,24,0,0,1,128,128Zm0-112a88.1,88.1,0,0,0-88,88c0,31.4,14.51,64.68,42,96.25a254.19,254.19,0,0,0,41.45,38.3,8,8,0,0,0,9.18,0A254.19,254.19,0,0,0,174,200.25c27.45-31.57,42-64.85,42-96.25A88.1,88.1,0,0,0,128,16Zm0,206c-16.53-13-72-60.75-72-118a72,72,0,0,1,144,0C200,161.23,144.53,209,128,222Z",
    color: "#FF3B30",
    fill: true,
    viewBox: "0 0 256 256",
  },
  blood_type: {
    // Phosphor: heart (256x256)
    path: "M178,40c-20.65,0-38.73,8.88-50,23.89C116.73,48.88,98.65,40,78,40a62.07,62.07,0,0,0-62,62c0,70,103.79,126.66,108.21,129a8,8,0,0,0,7.58,0C136.21,228.66,240,172,240,102A62.07,62.07,0,0,0,178,40ZM128,214.8C109.74,204.16,32,155.69,32,102A46.06,46.06,0,0,1,78,56c19.45,0,35.78,10.36,42.6,27a8,8,0,0,0,14.8,0c6.82-16.67,23.15-27,42.6-27a46.06,46.06,0,0,1,46,46C224,155.61,146.24,204.15,128,214.8Z",
    color: "#FF2D55",
    fill: true,
    viewBox: "0 0 256 256",
  },
  children_count: {
    // Phosphor: smiley (children face, 256x256)
    path: "M92,140a12,12,0,1,1,12-12A12,12,0,0,1,92,140Zm72-24a12,12,0,1,0,12,12A12,12,0,0,0,164,116Zm-12.27,45.23a45,45,0,0,1-47.46,0,8,8,0,0,0-8.54,13.54,61,61,0,0,0,64.54,0,8,8,0,0,0-8.54-13.54ZM232,128A104,104,0,1,1,128,24,104.11,104.11,0,0,1,232,128Zm-16,0a88.11,88.11,0,0,0-84.09-87.91C120.32,56.38,120,71.88,120,72a8,8,0,0,0,16,0,8,8,0,0,1,16,0,24,24,0,0,1-48,0c0-.73.13-14.3,8.46-30.63A88,88,0,1,0,216,128Z",
    color: "#34C759",
    fill: true,
    viewBox: "0 0 256 256",
  },
  cesarean_count: {
    // Phosphor: first-aid / medical cross (256x256)
    path: "M216,88H168V40a16,16,0,0,0-16-16H104A16,16,0,0,0,88,40V88H40a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16H88v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V168h48a16,16,0,0,0,16-16V104A16,16,0,0,0,216,88Zm0,64H160a8,8,0,0,0-8,8v56H104V160a8,8,0,0,0-8-8H40V104H96a8,8,0,0,0,8-8V40h48V96a8,8,0,0,0,8,8h56Z",
    color: "#5AC8FA",
    fill: true,
    viewBox: "0 0 256 256",
  },
  phone: {
    // Phosphor: phone (256x256)
    path: "M222.37,158.46l-47.11-21.11-.13-.06a16,16,0,0,0-15.17,1.4,8.12,8.12,0,0,0-.75.56L134.87,160c-15.42-7.49-31.34-23.29-38.83-38.51l20.78-24.71c.2-.25.39-.5.57-.77a16,16,0,0,0,1.32-15.06l0-.12L97.54,33.64a16,16,0,0,0-16.62-9.52A56.26,56.26,0,0,0,32,80c0,79.4,64.6,144,144,144a56.26,56.26,0,0,0,55.88-48.92A16,16,0,0,0,222.37,158.46ZM176,208A128.14,128.14,0,0,1,48,80,40.2,40.2,0,0,1,82.87,40a.61.61,0,0,0,0,.12l21,47L83.2,111.86a6.13,6.13,0,0,0-.57.77,16,16,0,0,0-1,15.7c9.06,18.53,27.73,37.06,46.46,46.11a16,16,0,0,0,15.75-1.14,8.44,8.44,0,0,0,.74-.56L168.89,152l47,21.05h0s.08,0,.11,0A40.21,40.21,0,0,1,176,208Z",
    color: "#34C759",
    fill: true,
    viewBox: "0 0 256 256",
  },
  star: {
    // Phosphor outline: star (256x256 viewBox)
    path: "M128,189.09l54.72,33.65a8.4,8.4,0,0,0,12.52-9.17l-14.88-62.79,48.7-42A8.46,8.46,0,0,0,224.27,94L160.36,88.8,135.74,29.2a8.36,8.36,0,0,0-15.48,0L95.64,88.8,31.73,94a8.46,8.46,0,0,0-4.79,14.83l48.7,42L60.76,213.57a8.4,8.4,0,0,0,12.52,9.17Z",
    color: "#FFD60A",
    viewBox: "0 0 256 256",
    strokeWidth: "16",
  },
};

/**
 * Create an icon DOM element (colored square with SVG).
 * @param {string} name - field name from ICONS
 * @returns {HTMLElement}
 */
export function createIcon(name) {
  const def = ICONS[name];
  if (!def) return document.createElement("span");

  const span = document.createElement("span");
  span.className = "ios-cell__icon";
  span.style.background = def.color;

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", "18");
  svg.setAttribute("height", "18");
  svg.setAttribute("viewBox", def.viewBox ?? "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");

  if (def.fill) {
    svg.setAttribute("fill", "white");
    svg.setAttribute("stroke", "none");
  } else {
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "white");
    svg.setAttribute("stroke-width", def.strokeWidth ?? "1.5");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
  }

  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", def.path);
  svg.appendChild(path);
  span.appendChild(svg);

  return span;
}

/**
 * Create "Add Phone" icon - tint-colored plus circle, no background square.
 * @returns {HTMLElement}
 */
export function createAddPhoneIcon() {
  const span = document.createElement("span");
  span.style.display = "inline-flex";
  span.style.alignItems = "center";
  span.style.justifyContent = "center";
  span.style.width = "29px";
  span.style.height = "29px";
  span.style.flexShrink = "0";
  span.style.marginRight = "12px";

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", "22");
  svg.setAttribute("height", "22");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("fill", "currentColor");

  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("fill-rule", "evenodd");
  path.setAttribute("clip-rule", "evenodd");
  path.setAttribute(
    "d",
    "M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12.75 9a.75.75 0 0 0-1.5 0v2.25H9a.75.75 0 0 0 0 1.5h2.25V15a.75.75 0 0 0 1.5 0v-2.25H15a.75.75 0 0 0 0-1.5h-2.25V9Z",
  );

  svg.appendChild(path);
  span.appendChild(svg);

  return span;
}
