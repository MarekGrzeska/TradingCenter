// The iOS app's configuration. The back ends' addresses, the Entra registration and the bundle id come from the
// environment at build time (RUNBOOK.md); nothing secret belongs here, the app ships to the phone as it is.
import type { ExpoConfig } from "expo/config";

// The token APNs hands out follows the signature, not the JS build: a Release installed from Xcode is signed for development
// and gets a sandbox token, so only a store/TestFlight build sets IOS_APS_ENVIRONMENT=production.
const apsEnvironment = process.env.IOS_APS_ENVIRONMENT === "production" ? "production" : "development";

const config: ExpoConfig = {
  name: "TradingCenter",
  slug: "tradingcenter",
  scheme: "tradingcenter",
  version: "0.1.0",
  orientation: "default",
  userInterfaceStyle: "dark",
  backgroundColor: "#14120F",
  // Drawn by `scripts/make-icon.py`: 1024x1024, no alpha.
  icon: "./assets/icon.png",
  platforms: ["ios"],
  ios: {
    // [BUNDLE_ID] is set with the operator's Apple Developer account (design.md, open question).
    bundleIdentifier: process.env.IOS_BUNDLE_ID ?? "dev.tradingcenter.app",
    supportsTablet: false,
    appleTeamId: process.env.APPLE_TEAM_ID,
    buildNumber: process.env.IOS_BUILD_NUMBER ?? "1",
    // Only the system's encryption (HTTPS): App Store Connect then does not ask about it per build.
    config: { usesNonExemptEncryption: false },
    infoPlist: {
      NSFaceIDUsageDescription: "TradingCenter prosi o Face ID przed zmianą konta demo i zamknięciem pozycji na koncie live.",
      NSAlarmKitUsageDescription: "TradingCenter dzwoni jak budzik, gdy odpala alert z włączonym alarmem.",
    },
    // An alert with an alarm is pushed time-sensitive, through Focus; no request to Apple needed, unlike critical alerts.
    ...(process.env.IOS_PUSH === "off" ? {} : { entitlements: { "com.apple.developer.usernotifications.time-sensitive": true } }),
  },
  plugins: [
    "expo-router",
    "expo-secure-store",
    ["expo-local-authentication", { faceIDPermission: "TradingCenter prosi o Face ID przed zmianą konta demo i zamknięciem pozycji na koncie live." }],
    // A voice message to the agent is turned into text by the workbench and deleted from the phone.
    ["expo-audio", { microphonePermission: "TradingCenter nagrywa głosówkę do agenta, przepisuje ją na tekst i kasuje nagranie." }],
    // A free Apple account cannot sign the Push Notifications capability: `IOS_PUSH=off` builds without it, and `extra.push` keeps the app from asking.
    ...(process.env.IOS_PUSH === "off" ? [] : [["expo-notifications", { mode: apsEnvironment }] as [string, unknown]]),
    // The alert alarm: an extension that turns an alarm push into an AlarmKit alarm. Pointless without push.
    ...(process.env.IOS_PUSH === "off" ? [] : ["./plugins/with-alarm-extension.js"]),
  ],
  experiments: { typedRoutes: true },
  extra: {
    tenantId: process.env.EXPO_PUBLIC_ENTRA_TENANT_ID,
    clientId: process.env.EXPO_PUBLIC_ENTRA_CLIENT_ID,
    workbenchScope: process.env.EXPO_PUBLIC_WORKBENCH_SCOPE,
    gatewayScope: process.env.EXPO_PUBLIC_GATEWAY_SCOPE,
    workbenchUrl: process.env.EXPO_PUBLIC_WORKBENCH_URL,
    gatewayUrl: process.env.EXPO_PUBLIC_GATEWAY_URL,
    liveGatewayUrl: process.env.EXPO_PUBLIC_LIVE_GATEWAY_URL,
    push: process.env.IOS_PUSH === "off" ? "off" : "on",
    apns: apsEnvironment === "production" ? "production" : "sandbox",
  },
};

export default config;
