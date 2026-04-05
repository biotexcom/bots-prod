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
    // Heroicons solid: map-pin (24x24, fill white)
    path: "M11.54 22.351l.07.04.028.016a.76.76 0 0 0 .723 0l.028-.015.071-.041a16.975 16.975 0 0 0 1.144-.742 19.58 19.58 0 0 0 2.683-2.282c1.944-1.99 3.963-4.98 3.963-8.827a8.25 8.25 0 0 0-16.5 0c0 3.846 2.02 6.837 3.963 8.827a19.58 19.58 0 0 0 3.804 3.011l.023.013ZM12 12.75a3.75 3.75 0 1 0 0-7.5 3.75 3.75 0 0 0 0 7.5Z",
    color: "#FF3B30",
    fill: true,
  },
  blood_type: {
    // Heroicons solid: heart (24x24, fill white)
    path: "m11.645 20.91-.007-.003-.022-.012a15.247 15.247 0 0 1-.383-.218 25.18 25.18 0 0 1-4.244-3.17C4.688 15.36 2.25 12.174 2.25 8.25 2.25 5.322 4.714 3 7.688 3A5.5 5.5 0 0 1 12 5.052 5.5 5.5 0 0 1 16.313 3c2.973 0 5.437 2.322 5.437 5.25 0 3.925-2.438 7.111-4.739 9.256a25.175 25.175 0 0 1-4.244 3.17 15.247 15.247 0 0 1-.383.219l-.022.012-.007.004-.003.001a.752.752 0 0 1-.704 0l-.003-.001Z",
    color: "#FF2D55",
    fill: true,
  },
  children_count: {
    // Heroicons solid: user-group (24x24, fill white)
    path: "M8.25 6.75a3.75 3.75 0 1 1 7.5 0 3.75 3.75 0 0 1-7.5 0ZM15.75 9.75a3 3 0 1 1 6 0 3 3 0 0 1-6 0ZM2.25 9.75a3 3 0 1 1 6 0 3 3 0 0 1-6 0ZM6.31 15.117A6.745 6.745 0 0 1 12 12a6.745 6.745 0 0 1 6.709 7.498.75.75 0 0 1-.372.568A12.696 12.696 0 0 1 12 21.75c-2.305 0-4.47-.612-6.337-1.684a.75.75 0 0 1-.372-.568 6.787 6.787 0 0 1 1.019-4.38Z",
    color: "#34C759",
    fill: true,
  },
  cesarean_count: {
    // Heroicons solid: plus-circle (24x24, fill white)
    path: "M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12.75 9a.75.75 0 0 0-1.5 0v2.25H9a.75.75 0 0 0 0 1.5h2.25V15a.75.75 0 0 0 1.5 0v-2.25H15a.75.75 0 0 0 0-1.5h-2.25V9Z",
    color: "#5AC8FA",
    fill: true,
  },
  phone: {
    // Heroicons solid: phone (24x24, fill white)
    path: "M1.5 4.5a3 3 0 0 1 3-3h1.372c.86 0 1.61.586 1.819 1.42l1.105 4.423a1.875 1.875 0 0 1-.694 1.955l-1.293.97c-.135.101-.164.249-.126.352a11.285 11.285 0 0 0 6.697 6.697c.103.038.25.009.352-.126l.97-1.293a1.875 1.875 0 0 1 1.955-.694l4.423 1.105c.834.209 1.42.959 1.42 1.82V19.5a3 3 0 0 1-3 3h-2.25C8.552 22.5 1.5 15.448 1.5 6.75V4.5Z",
    color: "#30D158",
    fill: true,
  },
  star: {
    // Heroicons solid: star (24x24, fill)
    path: "M10.788 3.21c.448-1.077 1.976-1.077 2.424 0l2.082 5.006 5.404.434c1.164.093 1.636 1.545.749 2.305l-4.117 3.527 1.257 5.273c.271 1.136-.964 2.033-1.96 1.425L12 18.354 7.373 21.18c-.996.608-2.231-.29-1.96-1.425l1.257-5.273-4.117-3.527c-.887-.76-.415-2.212.749-2.305l5.404-.434 2.082-5.005Z",
    color: "#FFD60A",
    fill: true,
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
