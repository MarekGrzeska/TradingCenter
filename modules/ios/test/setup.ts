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

// The microphone: a recorder that records nothing and leaves one file, and permission a test can refuse
// (`globalThis.micGranted = false`). Deleted files are listed in `globalThis.deletedFiles`.
jest.mock("expo-audio", () => {
  const recorder = { uri: "file:///cache/voice.m4a", stop: async () => undefined, prepareToRecordAsync: async () => undefined, record: () => undefined, getStatus: () => ({ durationMillis: 0 }) };
  const granted = () => ({ granted: (globalThis as { micGranted?: boolean }).micGranted !== false });
  return {
    AudioQuality: { MIN: 0, LOW: 32, MEDIUM: 64, HIGH: 96, MAX: 127 },
    IOSOutputFormat: { MPEG4AAC: "aac " },
    useAudioRecorder: () => recorder,
    useAudioRecorderState: () => ({ isRecording: false, durationMillis: 0, canRecord: true }),
    getRecordingPermissionsAsync: async () => granted(),
    requestRecordingPermissionsAsync: async () => granted(),
    setAudioModeAsync: async () => undefined,
  };
});
jest.mock("expo-file-system", () => ({
  File: class {
    uri: string;
    constructor(uri: string) {
      this.uri = uri;
    }
    get exists() {
      return true;
    }
    delete() {
      const g = globalThis as { deletedFiles?: string[] };
      g.deletedFiles = [...(g.deletedFiles ?? []), this.uri];
    }
  },
}));
