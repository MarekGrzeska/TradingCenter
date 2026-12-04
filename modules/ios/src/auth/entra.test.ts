import { nameFromIdToken } from "./entra.ts";

const token = (claims: object) => `h.${btoa(JSON.stringify(claims)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}.s`;

describe("nameFromIdToken", () => {
  it("reads the name, falling back to the user name", () => {
    expect(nameFromIdToken(token({ name: "Marek" }))).toBe("Marek");
    expect(nameFromIdToken(token({ preferred_username: "m@example.com" }))).toBe("m@example.com");
  });

  it("returns null for what cannot be read", () => {
    expect(nameFromIdToken(undefined)).toBeNull();
    expect(nameFromIdToken("nonsense")).toBeNull();
  });
});
