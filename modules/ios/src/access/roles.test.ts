import { tabsFor } from "./roles.ts";

describe("tabsFor", () => {
  it("gives an admin every tab, a viewer only the archives and a person with no role nothing", () => {
    expect(tabsFor(["admin"])).toEqual(["market", "account", "agent", "signals", "archives"]);
    expect(tabsFor(["viewer"])).toEqual(["archives"]);
    expect(tabsFor([])).toEqual([]);
  });
});
