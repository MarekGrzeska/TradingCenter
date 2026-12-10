# ios

The iPhone app: **Rynek** (live candles, indicators, the agent's drawings), **Konto** (demo and live account, read-only
beside two Face-ID-guarded writes), **Agent** (the conversation), **Automatyka** (route `signals`: alerts — written, changed and removed here too, push or Telegram or both — strategies,
teams, and the automations with their runs; run and cancel after Face ID, never edited) and **Archiwa** (Polymarket,
news, social, the artifacts runs saved — searched by the package, read in a WebView with JavaScript off, deleted by
swiping after Face ID — and, for an admin, **Alerty**: every fire of every rule, read back page by page and opened whole,
with a button to the chart or artifact it points at). A tapped push and an alarm's "Otwórz" open their fire there. An
agent reply's `tradingcenter://artifacts/<id>` is a tappable link to that preview; every other address stays text. A consumer like `modules/terminal` and `modules/pocket`: it publishes nothing and reads the
workbench and the gateways through their published contracts, with its own Entra registration `app-tradingcenter-ios`.
Specified by `openspec/changes/ios-app` (`ios-app`, `ios-identity`, `ios-chart`, `ios-accounts`, `alerts-push`) and
`openspec/changes/ios-alert-rules` (`ios-alerts`), `openspec/changes/automations-in-the-app` (`ios-artifacts`,
`ios-automations`) `openspec/changes/alert-alarm` (`ios-alarm`) and `openspec/changes/alert-inbox` (`ios-alert-inbox`). Every write goes through `src/access/guard.ts`: Face ID first, nothing sent on a refusal.

Expo SDK 58 / React Native 0.88, `expo-router`, a development build (not Expo Go), the same stack as AgenticEnglish's
`apps/mobile`. **The phone never places an order.**

| | |
|---|---|
| `pnpm install` | own lock, like the terminal and pocket |
| `pnpm test` · `pnpm typecheck` · `pnpm lint` | Jest (`jest-expo`) · `tsc` · `tsc --noEmit` |
| `pnpm contract:check` | the wire types are generated from the workbench's Python, as the terminal's are |
| `pnpm island:build` | bundles the chart page into `src/chart/islandHtml.generated.ts` (not committed; `test`, `typecheck` and `ios` run it) |
| `pnpm ios` | `expo run:ios`: needs Xcode, a device or simulator and `.env.local` (`.env.example`) |

## The chart

`chart-island/` is a page of its own — `lightweight-charts` and `packages/tc-chart` bundled by esbuild into one HTML string
with a Content-Security-Policy of `default-src 'none'`, loaded into a `react-native-webview`. It cannot make a network call.
The React Native shell owns everything on the wire: tokens, the one-time stream ticket, the socket, and closing it when the
app goes to the background; the page only draws what arrives as `postMessage` JSON (`src/chart/bridge.ts`). The same
`tc-chart` code draws the terminal's chart, so a drawing shape cannot differ between the two.

## The alert alarm

A rule with an alarm (`openspec/changes/alert-alarm`) is pushed time-sensitive with `marimba.caf` and an `alarm.fire` key.
The Notification Service Extension (`native/notification-service/`, iOS 26+) turns that into an AlarmKit alarm on receipt:
it rings through the silent switch and Focus, and "Otwórz" leaves its link for the app (`modules/alarm`,
`takePendingLink`). Without AlarmKit or permission the push itself, loud and time-sensitive, is what arrives.

- **The extension never checks the permission before `schedule`.** It starts cold for every push: there
  `authorizationState` is not `.authorized` yet even with the permission given, and `requestAuthorization` is refused
  ("Client has not provided an NSAlarmKitUsageDescription value", though both bundles carry it). Two alarms were lost
  that way on 10 December 2026, one of them at night, while the server said `delivered` — which only means Apple took
  the push. Why a push did not ring is in the phone's log: `sudo log collect --device-udid <udid> --last 15m`, then
  `log show … --predicate 'subsystem == "dev.tradingcenter.app" OR process == "mobiletimerd"'`.
- **After a build that touches `native/` or the plugin, hear it ring**: switch on the rule "TEST budzika" (push with an
  alarm, once; it fires on the next green M1 candle of US100 after a red one) with the app closed for a few minutes.
  A manual push minutes after another proves nothing about a cold start.
- `ios/` is generated: the extension target, the sound in both bundles and the intent in the app come from
  `plugins/with-alarm-extension.js` on every `expo prebuild`. Never edit them in Xcode.
- The sound is synthesised by `scripts/make-alarm-sound.py`; run it again rather than replacing the `.caf` by hand.
- A new capability (time-sensitive) or a new target needs a profile Apple has not issued yet: build once with
  `xcodebuild … -allowProvisioningUpdates`, after which `expo run:ios` signs as before.

## What breaks quietly

- `app.config.ts` reads `EXPO_PUBLIC_*` at **build** time. A build without them shows "Aplikacja bez konfiguracji" and names
  what it lacks; there is nothing to change after the build.
- A token is asked for per back end (`getToken("workbench" | "gateway")`): one refresh token, one access token each.
- The account is polled only while its tab is on screen and the app is in front (capital.com's 10 req/s is per account, and
  the terminal spends the same budget).
- The microphone in the Agent tab is `expo-audio`, a native module: a build from before it does not have it, so a JavaScript
  update alone is not enough. After adding a native module, `expo prebuild -p ios` and a new Release build.

`RUNBOOK.md` has the release steps.
