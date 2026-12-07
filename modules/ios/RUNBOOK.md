# Runbook: building and releasing the iPhone app

Written from the AgenticEnglish app's practice and not yet run for this one: the first TestFlight build (`openspec/changes/ios-app`,
task 4.7) is where this gets corrected.

## Once

1. `terraform apply` in `infra/` (the operator's, never CI's) creates `app-tradingcenter-ios`; `terraform output ios_entra_client_id`.
2. `deploy/scripts/fill-github-environment.sh` writes `IOS_APPLICATION_ID` to the environment `vps`; the next deploy admits the app.
3. Apple Developer: an App ID for the bundle id (`IOS_BUNDLE_ID`, default `dev.tradingcenter.app` — decide it before the first upload,
   it cannot change), the push capability, an APNs key (`.p8`). The key's text goes, on one line with `\n` for newlines, to the secret
   `ALERTS_APNS_KEY`, with `ALERTS_APNS_KEY_ID`, `ALERTS_APNS_TEAM_ID` and `ALERTS_APNS_TOPIC` (= the bundle id).
4. `.env.local` from `.env.example`: the tenant, the client id, both scopes, the two public addresses.

## Run on a device

```
pnpm install
pnpm ios --device        # APPLE_TEAM_ID in the shell; builds ios/ (generated, not versioned) and installs the dev build
pnpm start               # Metro, on 8081 — only on the local network, never published
```

## A TestFlight build

Every upload needs a higher `IOS_BUILD_NUMBER` than the one before. `APP_BUILT_AT` is not used here.

```
IOS_BUILD_NUMBER=2 APPLE_TEAM_ID=… pnpm island:build
IOS_APS_ENVIRONMENT=production npx expo prebuild --platform ios --clean
# Xcode: Product → Archive → Distribute App → App Store Connect, or `eas build --platform ios --local`
```

A TestFlight build works for 90 days; rebuild before that.

## When something does not work

- **"Aplikacja bez konfiguracji"** — the build lacks `EXPO_PUBLIC_*`; the screen names which.
- **Sign-in loops to the same screen** — the redirect `tradingcenter://auth` is not on the registration (`infra/entra.tf`), or the tenant id is wrong.
- **Every request 401/403 after sign-in** — `IOS_APPLICATION_ID` is not in the caller lists yet (deploy after step 2), or the person has no role.
- **A blank chart** — the WebView's content process was killed; the app reloads the page and re-sends the last snapshot. A page that never says `ready` is a build without `pnpm island:build`.
- **Konto says "Źródło niedostępne"** — the gateway is out of reach; compare with the terminal. "Sesja wygasła" is a different thing: sign in again.
