import { focusManager } from "@tanstack/react-query";
import { ApiError } from "./api/http.ts";
import { SignInRequired } from "./auth/session.ts";
import { cachedAt, createQueryClient, trackAppState, writeErrorText } from "./query.ts";

describe("query", () => {
  it("does not retry a refusal or a missing sign-in, and retries a source that is out of reach twice", () => {
    const retry = createQueryClient().getDefaultOptions().queries?.retry as (n: number, e: unknown) => boolean;

    expect(retry(0, new SignInRequired())).toBe(false);
    expect(retry(0, new ApiError(422, "no"))).toBe(false);
    expect(retry(0, new ApiError(503, "down"))).toBe(true);
    expect(retry(2, new ApiError(503, "down"))).toBe(false);
  });

  it("says when cached data is shown for want of a network, and only then", () => {
    const base = { data: [1], isError: true, dataUpdatedAt: 123 };

    expect(cachedAt({ ...base, error: new TypeError("Network request failed") })).toBe(123);
    expect(cachedAt({ ...base, error: new ApiError(422, "no") })).toBeNull();
  });

  it("explains a write refused for want of a network", () => {
    expect(writeErrorText(new TypeError("Network request failed"))).toMatch(/Brak sieci/);
  });

  it("pauses fetching while the app is not in front", () => {
    trackAppState("background");
    expect(focusManager.isFocused()).toBe(false);
    trackAppState("active");
    expect(focusManager.isFocused()).toBe(true);
  });
});
