// Jest setup for the iOS app: the native modules that have no JavaScript side in tests get their official mocks or fakes.
jest.mock("@react-native-async-storage/async-storage", () => require("@react-native-async-storage/async-storage/jest/async-storage-mock"));
jest.mock("react-native-safe-area-context", () => require("react-native-safe-area-context/jest/mock").default);
// The chart page is not run in Jest; its props are kept so a test can speak as the page (`globalThis.chartPage.onMessage(...)`).
jest.mock("react-native-webview", () => ({
  WebView: (props: unknown) => {
    (globalThis as { chartPage?: unknown }).chartPage = props;
    return null;
  },
}));
jest.mock("expo-haptics", () => ({
  impactAsync: jest.fn(async () => undefined),
  notificationAsync: jest.fn(async () => undefined),
  ImpactFeedbackStyle: { Light: "light", Medium: "medium", Heavy: "heavy" },
  NotificationFeedbackType: { Success: "success", Warning: "warning", Error: "error" },
}));
jest.mock("expo-local-authentication", () => ({
  hasHardwareAsync: jest.fn(async () => true),
  isEnrolledAsync: jest.fn(async () => true),
  authenticateAsync: jest.fn(async () => ({ success: true })),
}));
jest.mock("expo-notifications", () => ({
  getPermissionsAsync: jest.fn(async () => ({ status: "granted" })),
  requestPermissionsAsync: jest.fn(async () => ({ status: "granted" })),
  getDevicePushTokenAsync: jest.fn(async () => ({ type: "ios", data: "ab".repeat(32) })),
  addNotificationResponseReceivedListener: jest.fn(() => ({ remove: jest.fn() })),
  getLastNotificationResponseAsync: jest.fn(async () => null),
}));
let mockUuidCounter = 0;
jest.mock("expo-crypto", () => ({
  randomUUID: () => `00000000-0000-4000-8000-${String(++mockUuidCounter).padStart(12, "0")}`,
}));

// A screen's tab is "on screen" unless a test says otherwise (`globalThis.tabFocused = false`).
jest.mock("expo-router", () => ({
  useIsFocused: () => (globalThis as { tabFocused?: boolean }).tabFocused !== false,
  Redirect: () => null,
  useRouter: () => ({ navigate: (globalThis as { navigate?: unknown }).navigate ?? (() => undefined) }),
}));
