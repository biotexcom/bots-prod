// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create iOS-style shimmer loading skeleton.
 * Matches 3-section layout: Personal Info (4 rows), Details (4 rows), Phones (2 rows).
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSkeleton() {
  const container = el("div", "scroll-container");

  container.appendChild(makeSkeletonSection(4));
  container.appendChild(makeSkeletonSection(4));
  container.appendChild(makeSkeletonSection(2));

  return {
    el: container,
    destroy() {
      container.remove();
    },
  };
}

/**
 * @param {number} rowCount
 * @returns {HTMLElement}
 */
function makeSkeletonSection(rowCount) {
  const section = el("div", "ios-section");
  for (let i = 0; i < rowCount; i++) {
    const row = el("div", "ios-cell ios-cell--static");

    const iconSkel = el("div", "ios-skeleton ios-skeleton--circle");
    row.appendChild(iconSkel);

    const labelSkel = el("div", "ios-skeleton");
    labelSkel.style.width = "40%";
    row.appendChild(labelSkel);

    const valueSkel = el("div", "ios-skeleton");
    valueSkel.style.width = "25%";
    valueSkel.style.marginLeft = "auto";
    row.appendChild(valueSkel);

    section.appendChild(row);
  }
  return section;
}
