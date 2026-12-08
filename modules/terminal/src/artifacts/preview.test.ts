import { describe, expect, it } from "vitest";
import { previewDocument } from "./preview";

describe("previewDocument", () => {
  it("puts the policy inside an existing head, so the doctype stays first", () => {
    const shown = previewDocument("<!DOCTYPE html><html><head><title>x</title></head><body>y</body></html>");

    expect(shown.startsWith("<!DOCTYPE html><html><head><meta http-equiv=\"Content-Security-Policy\"")).toBe(true);
  });

  it("puts it first in a fragment, with links opening a new tab", () => {
    expect(previewDocument("<p>x</p>")).toMatch(/^<meta [^>]+><base target="_blank"><p>x<\/p>$/);
  });
});
