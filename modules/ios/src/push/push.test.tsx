import { act, screen } from "@testing-library/react-native";
import * as Notifications from "expo-notifications";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { memoryStorage } from "../storage.ts";
import { parsePushLink } from "./links.ts";
import { PushBridge } from "./PushBridge.tsx";
import { registerDevice, unregisterDevice } from "./register.ts";

const mocked = Notifications as jest.Mocked<typeof Notifications>;

describe("push links", () => {
  it("opens the chart of an instrument at an interval, or a fire in Signals", () => {
    expect(parsePushLink("tradingcenter://chart/US100?interval=MINUTE_5")).toEqual({ kind: "chart", symbol: "US100", resolution: "MINUTE_5" });
    expect(parsePushLink("tradingcenter://chart/EUR%2FUSD")).toEqual({ kind: "chart", symbol: "EUR/USD", resolution: null });
    expect(parsePushLink("tradingcenter://signals/42")).toEqual({ kind: "signals", fireId: 42 });
    expect(parsePushLink("tradingcenter://alerts/rules/3")).toEqual({ kind: "rule", ruleId: 3 });
    expect(parsePushLink("tradingcenter://alerts")).toEqual({ kind: "rule", ruleId: null });
    expect(parsePushLink("tradingcenter://artifacts/17")).toEqual({ kind: "artifact", artifactId: 17 });
    expect(parsePushLink("tradingcenter://artifacts")).toEqual({ kind: "artifact", artifactId: null });
    expect(parsePushLink("tradingcenter://alerts/fires/12")).toEqual({ kind: "fire", fireId: 12 });
  });

  it("takes the app nowhere a push should not be able to", () => {
    for (const url of ["https://evil.example/chart/US100", "tradingcenter://account/1", "tradingcenter://signals/abc", "tradingcenter://chart/", "tradingcenter://alerts/rules/x", "tradingcenter://alerts/fires/x", "tradingcenter://artifacts/1/../x", undefined, 5]) {
      expect(parsePushLink(url)).toBeNull();
    }
  });
});

describe("registering the device", () => {
  const device = { id: 9, environment: "sandbox", app_version: "0.1.0", last_seen_at: "2026-12-04T10:00:00Z" };

  it("registers the token and remembers the id it was given, and withdraws it by that id", async () => {
    const http = fakeHttp({ "POST /alerts/devices": device, "DELETE /alerts/devices/9": null });
    const store = memoryStorage();

    expect(await registerDevice(http, { appVersion: "0.1.0", environment: "sandbox", store })).toEqual(device);
    await unregisterDevice(http, store);

    expect(http.calls).toEqual([{ method: "POST", path: "/alerts/devices" }, { method: "DELETE", path: "/alerts/devices/9" }]);
  });

  it("registers nothing when the operator refuses the permission", async () => {
    mocked.getPermissionsAsync.mockResolvedValueOnce({ status: "undetermined" } as never);
    mocked.requestPermissionsAsync.mockResolvedValueOnce({ status: "denied" } as never);
    const http = fakeHttp({});

    expect(await registerDevice(http, { appVersion: "0.1.0", environment: "sandbox", store: memoryStorage() })).toBeNull();
    expect(http.calls).toEqual([]);
  });

  it("does not fail signing out when the network is gone", async () => {
    const http = fakeHttp({ "DELETE /alerts/devices/9": new Error("offline") });

    await expect(unregisterDevice(http, memoryStorage({ "tradingcenter.push.deviceId": "9" }))).resolves.toBeUndefined();
  });
});

describe("PushBridge", () => {
  it("registers an admin's phone, and a viewer's never", async () => {
    const admin = fakeHttp({ "POST /alerts/devices": { id: 1, environment: "sandbox", app_version: "x", last_seen_at: "2026-12-04T10:00:00Z" } });
    await renderScreen(<PushBridge />, { workbench: admin, me: { roles: ["admin"], person: "p" } });
    await act(async () => undefined);
    expect(admin.calls.some((c) => c.method === "POST")).toBe(true);

    const viewer = fakeHttp({});
    await renderScreen(<PushBridge />, { workbench: viewer, me: { roles: ["viewer"], person: "p" } });
    await act(async () => undefined);
    expect(viewer.calls).toEqual([]);
    expect(screen.toJSON()).toBeNull();
  });

  it("takes a tapped push to the screen its link names", async () => {
    const navigate = jest.fn();
    (globalThis as { navigate?: unknown }).navigate = navigate;
    mocked.addNotificationResponseReceivedListener.mockClear();
    await renderScreen(<PushBridge />, { workbench: fakeHttp({ "POST /alerts/devices": { id: 1, environment: "sandbox", app_version: "x", last_seen_at: "2026-12-04T10:00:00Z" } }) });

    const listener = mocked.addNotificationResponseReceivedListener.mock.calls[0]?.[0] as (r: unknown) => void;
    await act(async () => listener({ notification: { request: { trigger: { payload: { link: "tradingcenter://signals/7" } }, content: { data: {} } } } }));

    expect(navigate).toHaveBeenCalledWith("/signals");

    await act(async () => listener({ notification: { request: { trigger: { payload: { link: "tradingcenter://artifacts/5" } }, content: { data: {} } } } }));
    expect(navigate).toHaveBeenLastCalledWith("/archives");

    await act(async () => listener({ notification: { request: { trigger: { payload: { link: "tradingcenter://alerts/fires/12" } }, content: { data: {} } } } }));
    expect(navigate).toHaveBeenLastCalledWith("/archives");
  });
});
