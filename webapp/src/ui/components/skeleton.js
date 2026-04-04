// @ts-check
import { el } from "../../utils/dom.js";

/**
 * Create shimmer loading skeleton matching form layout.
 * @returns {{ el: HTMLElement, destroy: () => void }}
 */
export function createSkeleton() {
  const container = el("div", "form-body");

  // Section 1: Contact fields (simplified — 4 bars)
  const section1Label = el("div", "skeleton-section");
  container.appendChild(section1Label);

  const group1 = el("div", "skeleton-group");
  for (let i = 0; i < 4; i++) {
    const row = el("div", "skeleton-row");
    const bar1 = el("div", "skeleton-bar");
    bar1.style.width = `${60 + i * 10}px`;
    const spacer = el("div");
    spacer.style.flex = "1";
    const bar2 = el("div", "skeleton-bar");
    bar2.style.width = `${80 - i * 15}px`;
    bar2.style.marginLeft = "auto";
    row.append(bar1, spacer, bar2);
    group1.appendChild(row);
  }
  container.appendChild(group1);

  // Section 2: Phones (simplified — 2 bars)
  const section2Label = el("div", "skeleton-section");
  section2Label.style.width = "70px";
  container.appendChild(section2Label);

  const group2 = el("div", "skeleton-group");
  for (let i = 0; i < 2; i++) {
    const row = el("div", "skeleton-row");
    const bar = el("div", "skeleton-bar");
    bar.style.flex = "1";
    row.appendChild(bar);
    group2.appendChild(row);
  }
  container.appendChild(group2);

  return {
    el: container,
    destroy() {
      container.remove();
    },
  };
}
