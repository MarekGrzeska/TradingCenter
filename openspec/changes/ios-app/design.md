## Context

Pełna analiza stanu jest w `docs/ios-terminal-analiza.html`. Wzorzec techniczny to `apps/mobile` z repozytorium
AgenticEnglish (Expo 58, Entra PKCE, Keychain, APNs bez pośrednika), działający na TestFlight. Ograniczenia, które
kształtują podejście:

- Terminal ma 5,3 tys. linii kodu wykresu na `lightweight-charts` 5.0.9, w tym 5 prymitywów rysunków agenta.
  Komponentów React DOM nie da się użyć w React Native.
- Subskrypcja `/market/ws/candles` zaczyna się od snapshotu i wymaga jednorazowego biletu na każde połączenie.
- Budżet capital.com to 10 zapytań/s na konto, a terminal odpytuje konto co 5 s.
- `packages/` ma dziś tylko Pythona. W korzeniu nie ma workspace pnpm, a każdy moduł TS ma własny lock.
- Wołający z przeglądarki na gatewayu live mogą tylko czytać i zamknąć wszystko. Aplikacja jest takim wołającym.

## Goals / Non-Goals

**Goals:**
- Wykres na telefonie z tymi samymi kształtami rysunków co w terminalu, z jednego źródła kodu.
- Zero nowych usług i portów. Push wprost z procesu workbencha do APNs.
- Aplikację da się odciąć jedną zmianą list wywołujących, bez dotykania terminala i pocketa.

**Non-Goals:**
- Android, iPad, widgety, Live Activities, jasny motyw: po pierwszym wydaniu.
- Wycofanie `pocket`: osobna zmiana po wydaniu.
- Zapis offline z kolejką synchronizacji.

## Decisions

### D1. Expo SDK 58 i React Native, nie Capacitor ani SwiftUI

Moduł `modules/ios` z `expo-router`, development buildem i `ios/` generowanym przez prebuild (nie wersjonowanym).
Build przez `expo run:ios` i `eas build --platform ios --local`. Wersje są przypięte do wydań starszych niż dwa
tygodnie. Testy: `jest-expo` i `@testing-library/react-native`. Kontrakty generuje kopia `scripts/contract.mjs`
z pocketa, a moduł ma własny lock pnpm, jak terminal i pocket.

*Odrzucone:*
- **Capacitor z terminalem**: terminal zakłada mysz, klawiaturę i dwa panele, więc na telefonie byłby wąskim
  desktopem.
- **SwiftUI**: drugi język i kontrakty w Swifcie, bez wspólnego kodu z niczym w repo.
- **Rozwój pocketa**: PWA na iOS nie ma Face ID, Keychain ani pewnego działania w tle.

### D2. Wykres jako wyspa WebView, sieć w powłoce

Strona wykresu (osobny bundle esbuild w `modules/ios/chart-island`, wstawiony jako jeden napis HTML do paczki aplikacji)
działa w `react-native-webview`. Skrypt jest wstawiony w dokument, więc CSP strony to
`default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:` — bez żadnego `connect-src`,
a nawigację poza nią blokuje `onShouldStartLoadWithRequest`. Powłoka RN trzyma hub gniazd (bilet, backoff, zamknięcie
na `AppState` → `background`), REST i tokeny. Most `postMessage` z JSON przenosi słownik terminala (`snapshot`, `bar`,
`status`, `error`), a do tego `indicators`, `drawings` i `theme`. W drugą stronę idą `tap(id)`, `range`, `older`
i `crosshair`. Snapshot ponad 2000 świec dzielimy na paczki po 1000.

*Odrzucone:*
- **Skia** (`victory-native`, `wagmi-charts`, własny rysunek) i **Swift Charts/DGCharts**: oś z lukami sesji,
  dociąganie historii, warstwy wskaźników i pięć prymitywów trzeba by napisać od nowa.
- **LightweightChartsIOS** (wrapper TradingView): nie ma pewności co do wtyczek v5, a wersja biblioteki byłaby
  w rękach wrappera. To plan B, jeśli spike M0 wypadnie źle.
- **Gniazdo wewnątrz WebView**: token w WebView i dwa miejsca reagujące na tło.

### D3. `packages/tc-chart`: pierwszy pakiet TypeScript, nie kopia

Do pakietu idą prymitywy (`*Primitive.ts`, `MarkPrimitive.ts`), `chartWindow.ts`, `timeCoordinates.ts`,
`data/merge.ts` i czysta część `useIndicatorLayers.ts` (mapowanie wskaźnika na serie), bez Reacta i DOM poza API
`lightweight-charts`. Pakiet przypina `lightweight-charts` 5.0.9 jako `peerDependency`. Terminal i wyspa zależą od
niego przez `file:../../packages/tc-chart`. Trzy warunki z `docs/architecture.md`:

1. **Kod nowy dla drugiego odbiorcy, identyczny od pierwszego dnia** (druga droga warunku 1). Odbiorcy to terminal
   i wyspa iOS. `scripts/measure-duplication.py` nie ma tu czego mierzyć, bo kopii nie ma.
2. **Różnice są parametrami**: motyw i gęstość pikseli przychodzą z wywołującego, bez gałęzi „jeśli iOS”.
3. **Każdy odbiorca testowany przy każdej zmianie**: `checks.yml` uruchamia zadania `terminal` i `ios` przy zmianie
   w `packages/tc-chart/`, a testy pakietu (Vitest) idą w obu.

*Odrzucone:* **kopia w wyspie**, choć ma precedens (pocket dzieli z terminalem kontrakt, nie komponenty).
Rysunki agenta to kontrakt w ruchu: nowy kształt przychodzi z workbencha i dwie kopie rozjadą się przy pierwszym.

### D4. Rejestracja `app-tradingcenter-ios` i token dla każdego odbiorcy

Nowa rejestracja w `infra/entra.tf`: `public_client` z adresem `tradingcenter://auth`, `required_resource_access`
do workbencha, gatewaya demo i gatewaya live, pre-autoryzacje jak dla pocketa (bez zgody w trakcie pytania) i output
`ios_entra_client_id`. W aplikacji `expo-auth-session` z PKCE. Jeden token odświeżający jest wymieniany na token
z zakresem danego odbiorcy, a `getToken(audience)` trzyma cache dla każdego odbiorcy w `expo-secure-store`
(`WHEN_UNLOCKED_THIS_DEVICE_ONLY`). W `docker-compose.yml` `IOS_APPLICATION_ID` trafia do list `BROWSER_` obu
gatewayów oraz do `REST_`, `ALERTS_REST_` i `STRATEGIES_REST_CALLER_APPLICATION_IDS`.
`IOS_APPLICATION_ID` jest zmienną *opcjonalną* (nie w `env.required`): brak oznacza GUID zerowy, którego żaden
token nie niesie, więc listy zachowują kształt, a deploy bez rejestracji nie staje. Aplikacja zostaje wpuszczona dopiero
przez `terraform apply` i wpisanie zmiennej, bez kolejności „najpierw sekret, potem merge”.

*Odrzucone:*
- **Platforma mobilna dodana do rejestracji terminala**: zgoda i odcięcie byłyby wspólne z terminalem. Pocket z tego
  samego powodu ma własną rejestrację.
- **`react-native-msal`**: ostatnie wydanie w 2022.

### D5. Push z pakietu `alerts` przez `httpx` HTTP/2, bez pośrednika

Tabela `alerts.devices` (token unikalny, środowisko, wersja, `last_seen_at`, `disabled_at`, `disabled_reason`)
i kolumna `push_enabled` reguły, w migracji tylko dodającej, pod blokadą 8120. Trasy `POST /alerts/devices`
i `DELETE /alerts/devices/{id}`. Nadawca wysyła przez `httpx` z rozszerzeniem `http2` (nowa zależność `h2`) do
`api.push.apple.com` albo `api.sandbox.push.apple.com` według środowiska urządzenia. JWT ES256 podpisuje
`cryptography`, która już jest w zależnościach, i odnawia go co 50 minut. Wynik pushu to osobny zapis doręczenia
przy odpaleniu, w tym samym oknie ponowień co Telegram. Ustawienia `ALERTS_APNS_KEY`, `_KEY_ID`, `_TEAM_ID`,
`_TOPIC` są w środowisku `vps`. Brak któregoś wyłącza push i nie zatrzymuje startu.

*Odrzucone:*
- **Usługa push Expo albo inny pośrednik**: treść alertów przechodziłaby przez kolejną firmę.
- **Biblioteka APNs z PyPI**: `httpx` i `cryptography` wystarczają.

### D6. Rytm i cykl życia

Konto jest odpytywane co 10 s, tylko gdy jego zakładka jest widoczna i aplikacja jest na pierwszym planie. Na
`AppState` → `background` aplikacja zamyka gniazda, przerywa odczyty (`AbortController`) i zatrzymuje zapytania
TanStack Query (`focusManager`). Na `active` czyta od nowa. Cache zapytań jest zapisany w AsyncStorage z czasem
odczytu i daje stan bez sieci. Strumień czatu po powrocie z tła nie jest wznawiany: tura jest dokańczana odczytem
transkrypcji, bo workbench zapisuje ją w całości.

## Risks / Trade-offs

- **[Most WebView nie wyrobi albo gesty będą toporne]** → spike M0 przed resztą. Kryterium: 5000 świec przesuwa się
  płynnie na iPhonie, a snapshot przechodzi przez most w mniej niż 300 ms. Plan B: D2, wariant LightweightChartsIOS.
- **[Pierwszy pakiet TS zmienia zasadę współdzielenia]** → warunek 3 jest wpięty w CI w tej samej zmianie, a nie
  „później”. Terminal przechodzi na pakiet osobnym commitem z pełnym zestawem testów i e2e.
- **[Telefon i terminal razem zjadają budżet 10 req/s]** → 10 s, tylko na pierwszym planie, pull-to-refresh. Licznik
  zapytań gatewaya w logach pokaże, czy to wystarcza.
- **[Zamknięcie wszystkiego palcem w kieszeni]** → Face ID przed każdym zapisem, pytanie z listą, blokada bez sieci.
  Gateway i tak przyjmuje od aplikacji tylko odczyt i to jedno wywołanie.
- **[Pusta zmienna `IOS_APPLICATION_ID` zatrzyma deploy]** → zmienna jest opcjonalna, a brak to GUID zerowy w listach.
  Aplikację włącza `terraform apply` i `fill-github-environment.sh`, bez wymaganej kolejności względem merge.

## Migration Plan

1. `infra/`: `apply` operatora. `IOS_APPLICATION_ID` i `APNS_*` trafiają do środowiska `vps`
   (`fill-github-environment.sh`).
2. Merge backendu: listy wywołujących, migracja `alerts`, trasy urządzeń, nadawca APNs. Bez kluczy APNs push jest
   wyłączony i nic się nie zmienia.
3. Merge `tc-chart` z terminalem na pakiecie: zachowanie terminala bez zmian, e2e zielone.
4. Aplikacja na TestFlight etapami M0–M5 (tasks.md). Każdy etap jest wydaniem testowym.
5. Wycofanie: usunięcie `IOS_APPLICATION_ID` z list i deploy, co odcina aplikację. Push wyłącza się, gdy znikną
  `APNS_*`. Migracja tylko dodaje, więc obrazy `:prev` działają na nowym schemacie.

## Open Questions

- Identyfikator pakietu aplikacji (`[BUNDLE_ID]`) ustalamy przy zakładaniu identyfikatora w Apple Developer. Zespół
  jest ten sam co w AgenticEnglish, a schemat linków to `tradingcenter`.
