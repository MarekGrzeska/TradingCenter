## 1. M0 · Spike wykresu (przed resztą)

- [x] 1.1 Szkielet `modules/ios`: Expo 58, `expo-router`, dev build, własny lock pnpm, README i `.env.example`, zadanie `ios` w `checks.yml` (uruchamiane też zmianą w `packages/tc-chart/` i `modules/workbench/`)
- [x] 1.2 Wyspa `chart-island` (esbuild) w `react-native-webview` z LWC 5.0.9, jednym prymitywem i CSP bez sieci
- [x] 1.3 Świece US100 M5 na żywo z dev stacku: bilet i gniazdo w powłoce, most `snapshot`/`bar`, zamknięcie i nowy snapshot na `AppState`
- [ ] 1.4 Pomiar na iPhonie: 5000 świec, czas snapshotu przez most, gesty. Wynik zapisany w design.md (D2), decyzja: idziemy albo plan B

## 2. Entra i wdrożenie

- [x] 2.1 `infra/entra.tf`: `app-tradingcenter-ios` (publiczny klient, `tradingcenter://auth`), dostęp i pre-autoryzacje do workbencha i obu gatewayów, output `ios_entra_client_id`
- [x] 2.2 Zmienne opcjonalne (`assemble_env.py` OPTIONAL, workflow, `fill-github-environment.sh`): `IOS_APPLICATION_ID`, `ALERTS_APNS_*`
- [x] 2.3 `deploy/docker-compose.yml`: `IOS_APPLICATION_ID` w `BROWSER_` obu gatewayów oraz `REST_`, `ALERTS_REST_` i `STRATEGIES_REST_CALLER_APPLICATION_IDS`
- [x] 2.4 Test wdrożenia: `IOS_APPLICATION_ID` jest w listach odczytu, a w listach `/telegram` i `/youtube` go nie ma

## 3. `packages/tc-chart`

- [x] 3.1 Pakiet TS: prymitywy, `chartWindow`, `timeCoordinates`, `merge`, mapowanie warstw wskaźników. Motyw jako parametr, `lightweight-charts` jako peer
- [x] 3.2 Testy pakietu (Vitest) przeniesione z terminala razem z kodem
- [x] 3.3 Terminal importuje `tc-chart` przez `file:`. Testy, `typecheck` i `pnpm e2e` zielone bez zmian zachowania
- [x] 3.4 `checks.yml`: zmiana w `packages/tc-chart/` uruchamia `terminal` (z testami samego pakietu), a pakiet nie wchodzi do macierzy `packages` (Python). Zadanie `ios` dochodzi z modułem, w 1.1
- [x] 3.5 `docs/architecture.md`, „What may be shared”: `tc-chart` jako drugi przykład drogi „nowy kod, wielu odbiorców”

## 4. M1 · Szkielet aplikacji

- [x] 4.1 Motyw D·Tytan (tokeny, świece zielone i czerwone), komponenty bazowe, test kontrastu tokenów
- [x] 4.2 Logowanie PKCE, `getToken(audience)` z cache w Keychain, odświeżanie, wylogowanie
- [x] 4.3 `GET /me`: zakładki według roli, ekran braku dostępu
- [x] 4.4 Kontrakty: `scripts/contract.mjs` (agent, alerty, strategie, teams, polymarket, social, rynek) i `contract:check`. Skill `contract-sync` zna moduł iOS
- [x] 4.5 TanStack Query z cache w AsyncStorage, `focusManager` na `AppState`, stan bez sieci z czasem odczytu i blokadą zapisu
- [x] 4.6 Status źródeł: niedostępne źródło odróżnione od wygasłej sesji
- [ ] 4.7 Build lokalny i pierwszy TestFlight (wymaga Xcode i konta Apple — zostaje operatorowi); `modules/ios/RUNBOOK.md` napisany

## 5. M1 · Konto

- [x] 5.1 Konta demo, kapitał, pozycje. Odpytywanie co 10 s tylko na widocznej zakładce, pull-to-refresh
- [x] 5.2 Konto live w osobnej sekcji, gdy build zna jego adres
- [x] 5.3 Face ID (`expo-local-authentication`) przed przełączeniem aktywnego konta demo
- [x] 5.4 „Zamknij wszystko”: pytanie z listą, Face ID, wynik dla każdej pozycji i zlecenia, ponowny odczyt
- [x] 5.5 Test: żaden ekran nie ma akcji zlecenia. Odmowa Face ID nie wysyła żądania

## 6. M2 · Wykres

- [x] 6.1 Wyspa na `tc-chart`: wszystkie prymitywy, okno czasu, dociąganie starszych świec
- [x] 6.2 Interwały spośród zbieranych, lista instrumentów z wyszukiwarką
- [x] 6.3 Wskaźniki z katalogu archiwum, wybór zapamiętany per instrument
- [x] 6.4 Rysunki agenta: dotknięcie → arkusz z polami cen i etykietą, zapis i usunięcie przez kontrakt rysunków
- [x] 6.5 Polecenia wykresu agenta z własnym numerem na urządzeniu
- [x] 6.6 Układ poziomy na pełnym ekranie, celownik z OHLC na przytrzymanie
- [x] 6.7 Test strony wyspy: żądanie sieciowe zablokowane, wykres rysuje się z danych z mostu

## 7. M3 · Agent

- [x] 7.1 Czat: tura, strumień przez `expo/fetch`, wywołania narzędzi, lista sesji, renderer Markdown
- [x] 7.2 Dokończenie tury odczytem transkrypcji po powrocie z tła
- [x] 7.3 „Pokaż na wykresie” przy odpowiedzi, która ustawiła wykres

## 8. M4 · Push w `alerts`

- [x] 8.1 Migracja: `alerts.devices`, `push_enabled` reguły, zapis doręczenia pushu przy odpaleniu
- [x] 8.2 `POST`/`DELETE /alerts/devices` dla roli admin. Ponowna rejestracja tego samego tokenu odświeża wpis
- [x] 8.3 Nadawca APNs: `httpx[http2]`, JWT ES256 z `cryptography`, środowisko według urządzenia, nieważny token wyłącza urządzenie
- [x] 8.4 Push w doręczeniu reguły obok Telegrama: osobny wynik, wspólny sufit, okno ponowień
- [x] 8.5 Bez `ALERTS_APNS_*`: start, rejestracje przyjmowane, „brak APNs”, trasa stanu mówi, że push jest wyłączony
- [x] 8.6 Przełącznik pushu reguły w terminalu (Alerts) i kontrakt `contract-sync`
- [ ] 8.7 W aplikacji: rejestracja urządzenia po zalogowaniu, wyrejestrowanie przy wylogowaniu, link z pushu do wykresu albo odpalenia

## 9. M4–M5 · Sygnały i archiwa

- [ ] 9.1 Alerty: odpalenia z dziś, włączanie i wyłączanie reguł
- [ ] 9.2 Strategie: lista, krzywa kapitału, statystyki, ostatnie sygnały (tylko odczyt)
- [ ] 9.3 Zespoły: monitor uruchomień i ręczne uruchomienie
- [ ] 9.4 Archiwa: Polymarket, News, Social z decyzjami UX pocketa, widok viewera bez akcji zapisu

## 10. Zamknięcie

- [ ] 10.1 `CLAUDE.md`: wiersz `modules/ios` w mapie, polecenia i porty (bez portu, Metro na 8081 tylko lokalnie)
- [ ] 10.2 `review.md` ze sprawdzeniem scenariuszy (test każdego scenariusza albo luka)
- [ ] 10.3 `openspec validate ios-app --strict`
