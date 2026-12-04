## Verdict

Aplikacja iOS jest zaimplementowana w całości po stronie kodu: tożsamość i role, wykres (rysunki, wskaźniki, polecenia agenta, układ poziomy), konto z Face ID, agent z dokończeniem tury z transkrypcji, sygnały, archiwa i push (backend w `alerts`, rejestracja i linki w aplikacji). Wszystko, co da się sprawdzić bez telefonu, jest sprawdzone testem. **Nie jest sprawdzone nic, co wymaga urządzenia**: pomiar 5000 świec i gestów (1.4), build i TestFlight (4.7), Face ID, WebView na prawdziwym iOS, APNs wobec Apple. Te zadania zostają otwarte w `tasks.md` i są pracą operatora (RUNBOOK.md).

## Verified

| Komenda | Wynik |
|---|---|
| `pnpm test` w `modules/ios` | 26 zestawów, 123 testy, zielone |
| `tsc -p .` w `modules/ios` | czysto |
| `node scripts/contract.mjs check` | „Every contract is up to date.” |
| `openspec validate ios-app --strict` | „Change 'ios-app' is valid” |
| `uv run pytest tests/test_guide_ceiling.py` (scripts) | 4 passed, `CLAUDE.md` pod sufitem |
| CI każdego PR grupy (#430–#437) | `ios`, `openspec`, a przy grupach dotykających backendu `workbench`, `terminal`, `scripts`, `packages`, `infra` — zielone przed merge |
| `expo export --platform ios` (grupa 1) | bundle Hermes powstaje, Metro rozwiązuje wszystkie importy |

## Findings

| Severity | Where | Finding | Status |
|---|---|---|---|
| medium | `src/market/useChart.ts` `useAgentChart` | Gdy archiwum nie potrafi powiedzieć, co zbiera (błąd `pairs`), połowa „symbol/interwał” czeka, a reszta polecenia (wskaźniki, kadr) jest stosowana przy każdym odpytaniu, bo kursor zostaje. Kadr może więc wrócić co 15 s, dopóki archiwum milczy. | open — celowe (tak samo w terminalu), do obejrzenia na urządzeniu |
| low | `app/_layout.tsx` `PushBridge` | `router.navigate` z pushu startowego może zostać zignorowane, jeśli nawigator nie jest jeszcze gotowy. Nie sprawdzone bez urządzenia. | open |
| low | `src/signals/SignalsScreen.tsx` | Historie reguł czytane są dla pierwszych 30 reguł jednym zapytaniem; przy większej liczbie reguł „dziś” jest niepełne. | open — limit świadomy |
| info | `SignalsScreen` strategie | „Ostatnie sygnały” to ostatnie transakcje ostatniego zakończonego badania: `strategy_signal` jest narzędziem MCP, nie trasą REST, a telefon nie czyta MCP. | decyzja |
| info | `AccountScreen.test`, `SignalsScreen.test` | Testy ekranów potrzebowały `testTimeout` 30 s i `asyncUtilTimeout` 5 s, bo zimny runner CI nie mieści się w domyślnych 5 s/1 s. | FIXED (#435, #437) |

## Spec coverage

| Requirement / Scenario | Proven by |
|---|---|
| **ios-identity** · Własna rejestracja publicznego klienta | `scripts/tests/test_deploy_compose.py` (`IOS_APPLICATION_ID` w listach odczytu, nie w `/telegram` i `/youtube`) |
| Scenario: Aplikacja pyta o bota Telegrama | `test_deploy_compose.py` (id poza listą `/telegram`) + istniejące testy `caller_access` workbencha |
| Scenario: Odcięcie telefonu | `test_deploy_compose.py` (jedna zmienna w każdej liście; usunięcie ją opróżnia) |
| Requirement: Logowanie PKCE | `src/auth/entra.test.ts` |
| Scenario: Wygasła sesja | `session.test.ts` „signs out when Microsoft refuses the refresh, and does not when only the network is away” |
| Requirement: Token dla każdego odbiorcy, w Keychain | `session.test.ts` „keeps a token for each audience…”, „hands out the cached token…” |
| Scenario: Ekran konta po ekranie wykresu | `http.test.ts` „sends the token of its audience…”, `session.test.ts` |
| Requirement/Scenario: Gość bez roli | `roles.test.ts`, `gates.test.tsx` „names the account that has no role and lets it sign out” |
| **ios-app** · Konsument, nic nie publikuje | — |
| Scenario: Kontrakt workbencha się zmienia | `pnpm contract:check` w zadaniu `ios` CI |
| Scenario: Aplikacja nie zna klucza | `src/noSecrets.test.ts` |
| Requirement: Pięć zakładek i zakres | `roles.test.ts` |
| Scenario: Operator szuka edytora strategii | `SignalsScreen.test` „shows a strategy's report…” (tylko `GET`; krzywa kapitału jest w widoku, bez własnej asercji) |
| Scenario: Reguła alertu wyłączona z telefonu | `SignalsScreen.test` „switches a rule off through the contract” (`RulePatch` niesie wyłącznie `enabled`) |
| Requirement/Scenario: Rola decyduje o tym, co widać (viewer) | `roles.test.ts`, `ArchivesScreen.test` „offers a viewer no write at all” |
| Requirement: Czat z agentem; Scenario: Telefon zablokowany | `useConversation.test` „reads the reply from the transcript when the stream is lost mid-turn…” |
| Scenario: Powrót z tła | `query.test.ts` „pauses fetching while the app is not in front” — odczyt po powrocie to `focusManager` TanStack Query; **brak testu na całość** (luka częściowa) |
| Scenario: Samolot | `query.test.ts` „says when cached data is shown for want of a network”, `guard.test.ts` „does not even ask Face ID without a network” |
| Scenario: Kontrast tokenów | `src/contrast.test.ts` |
| Scenario: Build na produkcję | `gates.test.tsx` „lists what a build lacks”; **sam build to 4.7, luka** |
| **ios-chart** · Świece z archiwum na żywo; Scenario: Zmiana interwału | `island.test` „replaces the series on a new snapshot, so one interval never mixes with another”, `MarketScreen.test` „offers only the intervals the archive collects…” |
| Scenario: Ponowienie po zerwaniu | `candles.test` „asks for a new ticket for every connection…”, „reconnects after the socket drops, but not after a pause” |
| Scenario: Telefon w kieszeni przez godzinę | `candles.test` „closes the socket on pause and opens a new one with a new ticket on resume, holding nothing meanwhile” |
| Requirement/Scenario: Warstwa rysująca bez sieci | `island.test` „forbids every network request in its Content-Security-Policy…”, „carries the chart library…”, „says it is ready, and draws the candles of a snapshot it is sent” |
| Scenario: Przesunięcie strefy z telefonu | `drawings.test` (patch strefy), `MarketScreen.test` „opens the sheet of a drawing that was tapped, and saves a changed price through the contract”; odczyt w terminalu to ten sam kontrakt rysunków |
| Scenario: EMA po ponownym uruchomieniu | `indicators.test` „remembers the choice per instrument…”, „joins the archive's numbers…”; ponowne uruchomienie na urządzeniu — luka częściowa |
| Scenario: Polecenie z terminalu, telefon wyłączony | `chartCommand.test`, `MarketScreen.test` „applies what the agent set the chart to and says so” (sprawdza zapis kursora 4) |
| Scenario: Obrót w trakcie strumienia | **luka** — układ poziomy to `useWindowDimensions` i ukryty pasek kart; test na urządzeniu |
| **ios-accounts** · Odczyt kont tylko na pierwszym planie | `AccountScreen.test` „makes no request while its tab is not on screen”, „polls every ten seconds…” |
| Scenario: Szukanie przycisku kupna | `AccountScreen.test` „offers no button that places, amends or closes a single order”, „has exactly two writing calls…”; po stronie gatewaya `browser_caller_may_reach` (dokładne ścieżki) i `test_in_production_a_browser_with_the_key_is_still_not_a_trader` |
| Scenario: Face ID odrzucone | `AccountScreen.test` „closes nothing when Face ID is refused”, `guard.test.ts` |
| Scenario: Jedna pozycja odmówiona | `AccountScreen.test` „shows what happened to each position and order, naming the one that was not closed, and reads the list again” |
| **alerts-push** · Rejestracja i wyrejestrowanie | `tests/alerts/test_push.py` (`test_registering_the_same_token_again…`, `test_the_device_routes…`), `push.test.tsx` „registers the token and remembers the id…” |
| Scenario: Viewer próbuje zarejestrować | `test_caller_access` (trasy `/devices` tylko dla administratora) + `PushBridge` nie rejestruje viewera (`push.test.tsx`) |
| Scenario: Telegram padł, push doszedł | `test_a_fire_with_push_goes_to_the_device_even_when_telegram_refuses` |
| Scenario: Alert strefy na US100 | `test_a_body_is_cut_to_150_characters_and_a_link_names_the_chart_or_the_fire`, `push.test.tsx` „opens the chart of an instrument at an interval…”, „takes a tapped push to the screen its link names” |
| Scenario: Wdrożenie bez klucza APNs | `test_without_apns_the_fire_says_so_and_telegram_still_delivers`, `test_push_is_off_unless_all_four_settings_are_there` |
| Scenario: Aplikacja odinstalowana | `test_a_dead_token_switches_the_device_off_and_the_next_fire_skips_it` |

## Gaps

- **1.4** pomiar na iPhonie (5000 świec, czas snapshotu przez most, gesty) — wynik ma wejść do `design.md` (D2) i rozstrzygnąć „idziemy albo plan B”. Dopóki go nie ma, cała część wykresu jest zbudowana na założeniu, nie na pomiarze.
- **4.7** build lokalny i TestFlight — wymaga Xcode i konta Apple; `RUNBOOK.md` opisuje kroki.
- Scenariusze „Obrót w trakcie strumienia”, „Powrót z tła” (całość), „Build na produkcję” — tylko na urządzeniu.
- Operator musi wykonać: Terraform `apply` (rejestracja `app-tradingcenter-ios`), zmienna `IOS_APPLICATION_ID` w środowisku GitHub `vps`, sekrety `ALERTS_APNS_*` (bez nich push zapisuje „brak APNs”, a Telegram działa), decyzja o bundle id.
- Face ID, WebView i APNs wobec Apple nie były uruchamiane; testy używają atrap (`expo-local-authentication`, `react-native-webview`, `expo-notifications`).
