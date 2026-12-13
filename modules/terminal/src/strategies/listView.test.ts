import { describe, expect, it } from "vitest";
import { DEFAULT_LIST_VIEW, readListView } from "./listView";

describe("readListView", () => {
  it("keeps what was saved and fills what a later version added", () => {
    const view = readListView(JSON.stringify({ by: "status", filter: { tag: "momentum" }, collapsed: ["status:rejected"] }));

    expect(view.by).toBe("status");
    expect(view.filter).toEqual({ ...DEFAULT_LIST_VIEW.filter, tag: "momentum" });
    expect(view.collapsed).toEqual(["status:rejected"]);
    expect(view.sort).toEqual(DEFAULT_LIST_VIEW.sort);
  });

  it("takes the default for a value nobody knows any more, and for what is not a layout at all", () => {
    const view = readListView(JSON.stringify({ by: "author", sort: { key: "stars" }, sectionOrder: 3, filter: { status: "odrzucona" } }));

    expect([view.by, view.sort.key, view.sectionOrder, view.filter.status]).toEqual(["group", "changed", "name", ""]);
    expect(readListView("[1, 2]").by).toBe("group");
    expect(readListView("{not json")).toBe(DEFAULT_LIST_VIEW);
  });
});
