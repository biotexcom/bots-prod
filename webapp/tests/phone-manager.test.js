// @ts-check
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { createPhoneManager, MAX_PHONES } from "../src/phone-manager.js";
import { readFileSync } from "node:fs";

/** @returns {import("../src/ui/components/phone-list.js").PhoneData} */
function makePhone(overrides = {}) {
  return {
    id: 1,
    phone: "+998901234567",
    country_code: "UZ",
    is_primary: true,
    has_telegram: false,
    telegram_username: null,
    has_whatsapp: false,
    ...overrides,
  };
}

describe("createPhoneManager", () => {
  describe("getPhones", () => {
    it("returns copy of initial phones", () => {
      const initial = [makePhone()];
      const mgr = createPhoneManager(initial);
      assert.equal(mgr.getPhones().length, 1);
      assert.equal(mgr.getPhones()[0].phone, "+998901234567");
    });
  });

  describe("add", () => {
    it("adds a new phone with temp negative id", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.add({
        phone: "+998917654321",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones().length, 2);
      assert.ok(mgr.getPhones()[1].id < 0);
    });

    it("auto-primary when adding to empty list", () => {
      const mgr = createPhoneManager([]);
      mgr.add({
        phone: "+998901234567",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones()[0].is_primary, true);
    });

    it("rejects when 10 phones exist", () => {
      const phones = Array.from({ length: 10 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+9989000000${i}`, is_primary: i === 0 }),
      );
      const mgr = createPhoneManager(phones);
      mgr.add({
        phone: "+998909999999",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones().length, 10);
    });

    it("still accepts the tenth phone", () => {
      const phones = Array.from({ length: 9 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+9989000000${i}`, is_primary: i === 0 }),
      );
      const mgr = createPhoneManager(phones);
      mgr.add({
        phone: "+998909999999",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones().length, 10);
    });
  });

  describe("canAdd", () => {
    it("true when < 10 phones", () => {
      assert.equal(createPhoneManager([makePhone()]).canAdd(), true);
    });

    it("true when 9 phones", () => {
      const phones = Array.from({ length: 9 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+9989000000${i}`, is_primary: i === 0 }),
      );
      assert.equal(createPhoneManager(phones).canAdd(), true);
    });

    it("false when 10 phones", () => {
      const phones = Array.from({ length: 10 }, (_, i) =>
        makePhone({ id: i + 1, phone: `+9989000000${i}`, is_primary: i === 0 }),
      );
      assert.equal(createPhoneManager(phones).canAdd(), false);
    });
  });

  describe("remove", () => {
    it("removes non-primary phone", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(2);
      assert.equal(mgr.getPhones().length, 1);
    });

    it("refuses to remove primary phone", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(1);
      assert.equal(mgr.getPhones().length, 2);
    });

    it("refuses to remove the only phone", () => {
      const mgr = createPhoneManager([makePhone({ id: 1, is_primary: false })]);
      mgr.remove(1);
      assert.equal(mgr.getPhones().length, 1);
    });
  });

  describe("canDelete", () => {
    it("false for primary", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, is_primary: false }),
      ]);
      assert.equal(mgr.canDelete(1), false);
    });

    it("false for only phone", () => {
      assert.equal(
        createPhoneManager([makePhone({ id: 1, is_primary: false })]).canDelete(1),
        false,
      );
    });

    it("true for non-primary with siblings", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, is_primary: false }),
      ]);
      assert.equal(mgr.canDelete(2), true);
    });

    it("false for unknown id", () => {
      assert.equal(createPhoneManager([makePhone()]).canDelete(999), false);
    });
  });

  describe("makePrimary", () => {
    it("sets target as primary, clears others", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.makePrimary(2);
      assert.equal(mgr.getPhones()[0].is_primary, false);
      assert.equal(mgr.getPhones()[1].is_primary, true);
    });
  });

  describe("update", () => {
    it("updates phone fields by id", () => {
      const mgr = createPhoneManager([makePhone({ id: 1 })]);
      mgr.update(1, {
        phone: "+998999999999",
        country_code: "UZ",
        is_primary: true,
        has_telegram: true,
        telegram_username: "newuser",
        has_whatsapp: true,
      });
      const p = mgr.getPhones()[0];
      assert.equal(p.phone, "+998999999999");
      assert.equal(p.has_telegram, true);
      assert.equal(p.telegram_username, "newuser");
    });

    it("no-op for unknown id", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.update(999, {
        phone: "+000",
        country_code: "XX",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.getPhones()[0].phone, "+998901234567");
    });
  });

  describe("isDirty", () => {
    it("false initially", () => {
      assert.equal(createPhoneManager([makePhone()]).isDirty(), false);
    });

    it("true after add", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.add({
        phone: "+998917654321",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.isDirty(), true);
    });

    it("true after remove", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.remove(2);
      assert.equal(mgr.isDirty(), true);
    });

    it("true after makePrimary", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.makePrimary(2);
      assert.equal(mgr.isDirty(), true);
    });

    it("true after field update", () => {
      const mgr = createPhoneManager([makePhone()]);
      mgr.update(1, {
        phone: "+998901234567",
        country_code: "UZ",
        is_primary: true,
        has_telegram: true,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.isDirty(), true);
    });

    it("false after add then remove returns to original", () => {
      const mgr = createPhoneManager([
        makePhone({ id: 1, is_primary: true }),
        makePhone({ id: 2, phone: "+998917654321", is_primary: false }),
      ]);
      mgr.add({
        phone: "+998930000000",
        country_code: "UZ",
        is_primary: false,
        has_telegram: false,
        telegram_username: null,
        has_whatsapp: false,
      });
      assert.equal(mgr.isDirty(), true);
      const added = mgr.getPhones().find((p) => p.phone === "+998930000000");
      mgr.remove(/** @type {number} */ (added?.id));
      assert.equal(mgr.isDirty(), false);
    });
  });

  describe("getPayload", () => {
    it("returns phones without id field", () => {
      const mgr = createPhoneManager([makePhone()]);
      const payload = mgr.getPayload();
      assert.equal(payload.length, 1);
      assert.equal("id" in payload[0], false);
      assert.equal(payload[0].phone, "+998901234567");
    });
  });
});

describe("MAX_PHONES is the single source of the cap", () => {
  it("is 10 and drives canAdd", () => {
    assert.equal(MAX_PHONES, 10);
    const phones = Array.from({ length: MAX_PHONES }, (_, i) =>
      makePhone({ id: i + 1, phone: `+9989000000${i}`, is_primary: i === 0 }),
    );
    assert.equal(createPhoneManager(phones).canAdd(), false);
  });

  it("is what the form's «N из M» counter reads — no hardcoded number", () => {
    // The counter used to hardcode 5 and kept saying «из 5» after the cap moved
    // to 10, which is the one cap text the manager actually sees.
    const src = readFileSync(
      new URL("../src/ui/screens/edit-phones.js", import.meta.url),
      "utf8",
    );
    assert.ok(
      src.includes("${MAX_PHONES} tadan ${total} ta"),
      "the counter must interpolate MAX_PHONES, not a literal",
    );
    assert.ok(!/из 5`/.test(src), "a literal «из 5» is back in the counter");
  });
});
