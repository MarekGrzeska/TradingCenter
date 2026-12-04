import { guardedWrite, WriteBlocked } from "./guard.ts";

describe("guardedWrite", () => {
  it("runs the action after the device confirmed the person", async () => {
    const action = jest.fn(async () => "done");

    expect(await guardedWrite({ reason: "r", offline: false, authenticate: async () => true }, action)).toBe("done");
  });

  it("sends nothing when Face ID is refused or cancelled", async () => {
    const action = jest.fn(async () => "done");

    await expect(guardedWrite({ reason: "r", offline: false, authenticate: async () => false }, action)).rejects.toMatchObject({ why: "denied" });
    expect(action).not.toHaveBeenCalled();
  });

  it("does not even ask Face ID without a network", async () => {
    const authenticate = jest.fn(async () => true);
    const action = jest.fn(async () => "done");

    await expect(guardedWrite({ reason: "r", offline: true, authenticate }, action)).rejects.toBeInstanceOf(WriteBlocked);
    expect(authenticate).not.toHaveBeenCalled();
    expect(action).not.toHaveBeenCalled();
  });
});
