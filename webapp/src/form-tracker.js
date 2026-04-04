// webapp/src/form-tracker.js
// @ts-check

/**
 * Create a dirty tracker that compares current values against initial snapshot.
 * @param {Record<string, string>} initial — snapshot of initial form values
 */
export function createDirtyTracker(initial) {
  /** @type {Record<string, string>} */
  const snapshot = { ...initial };

  return {
    /**
     * Check if any value differs from initial.
     * @param {Record<string, string>} current
     * @returns {boolean}
     */
    isDirty(current) {
      for (const key of Object.keys(snapshot)) {
        if ((current[key] ?? "") !== snapshot[key]) return true;
      }
      return false;
    },

    /**
     * Get only changed fields.
     * @param {Record<string, string>} current
     * @returns {Record<string, string>}
     */
    getChanges(current) {
      /** @type {Record<string, string>} */
      const changes = {};
      for (const key of Object.keys(snapshot)) {
        if ((current[key] ?? "") !== snapshot[key]) {
          changes[key] = current[key] ?? "";
        }
      }
      return changes;
    },
  };
}
