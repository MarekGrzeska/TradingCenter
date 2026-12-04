## Why

Z dala od biurka operator ma dziś `pocket` (PWA: archiwa i czat) i Telegram z alertami. Nie widzi na telefonie
konta, wykresu z rysunkami agenta ani sygnałów strategii, a „zamknij wszystko” na koncie live jest tylko w terminalu.
PWA na iOS nie ma Face ID ani Keychain, a Safari zawiesza karty w tle. Analiza z 4 grudnia 2026
(`docs/ios-terminal-analiza.html`) i wybrany projekt D·Tytan (płótno Claude Design „TradingCenter iOS — warianty dark
mode”, świece zielone i czerwone) dają zakres: na telefon idzie tylko to, na co trzeba zareagować w ciągu minut.

## What Changes

- Nowy moduł **`modules/ios`**: Expo SDK 58 i React Native, development build, budowanie lokalne, dystrybucja przez
  TestFlight. Konsument jak terminal i pocket: niczego nie publikuje, nie ma bazy ani tożsamości usługi.
- **Pięć zakładek**: Rynek (wykres i instrumenty), Konto, Agent, Sygnały (alerty, strategie, zespoły), Archiwa
  (Polymarket, News, Social). Konfiguracja, edytory zespołów i strategii, siatka wykresów, Telegram, użytkownicy
  i ustawienia agenta zostają w terminalu.
- **Wykres jako wyspa WebView** z `lightweight-charts` 5.0.9 i prymitywami rysunków agenta. Sieć, bilet WebSocket
  i tokeny są w natywnej powłoce, a WebView niczego nie ładuje z sieci.
- **Nowy pakiet `packages/tc-chart`** (pierwszy pakiet TypeScript): prymitywy, okno czasu, scalanie świec,
  mapowanie wskaźników, bez Reacta. Terminal przechodzi na niego bez zmiany zachowania. To dotyka zasady, którą
  CLAUDE.md nazywa load-bearing („What may be shared”), dlatego ta zmiana jest jej uzasadnieniem.
- **Konto**: odczyt kont demo i live. Jedyne zapisy to przełączenie aktywnego konta demo i „zamknij wszystko” na
  live, oba za Face ID. **Telefon nie składa zleceń.**
- **Push alertów** wprost do APNs z pakietu `alerts`, obok Telegrama: rejestr urządzeń, głęboki link do wykresu.
- **Entra**: nowa rejestracja publicznego klienta `app-tradingcenter-ios`, a jej id dopisany do list wywołujących
  workbencha, alertów, strategii i obu gatewayów. Do YouTube i Telegrama nie jest dopisany.
- `pocket` zostaje do pierwszego wydania iOS. O jego wycofaniu zdecyduje osobna zmiana.

## Capabilities

### New Capabilities
- `ios-app`: moduł jako całość: zakładki i zakres ekranów, role, praca w tle i bez sieci, czat z agentem, wygląd D·Tytan.
- `ios-identity`: logowanie Entra z PKCE, tokeny w Keychain, token dla każdego odbiorcy, wylogowanie, ekran braku dostępu.
- `ios-chart`: wyspa wykresu: snapshot i świece na żywo, powrót z tła, wskaźniki, rysunki agenta z edycją w arkuszu, poziomo, własny kursor poleceń wykresu.
- `ios-accounts`: konta i pozycje, rytm odpytywania, „zamknij wszystko” na live za Face ID, brak zleceń.
- `alerts-push`: urządzenia, wysyłka do APNs, treść i link, praca bez konfiguracji APNs, sprzątanie nieważnych tokenów.

### Modified Capabilities
Brak. Terminal, `agent-chart-control` i `alerts-delivery` zachowują swoje wymagania. Push jest drugim kanałem
w nowej capability, a terminal przechodzi na `tc-chart` bez zmiany zachowania.

## Impact

- **Nowe**: `modules/ios`, `packages/tc-chart`, w `alerts` tabela urządzeń z migracją (tylko dodającą), trasy
  urządzeń i nadawca APNs.
- **Zmienione**:
  - `modules/terminal`: wykres importuje `tc-chart`;
  - `infra/entra.tf`: rejestracja iOS, pre-autoryzacje i output;
  - `deploy/docker-compose.yml`: `IOS_APPLICATION_ID` w listach wywołujących;
  - `deploy/env.required` i środowisko GitHub `vps`: `IOS_APPLICATION_ID`, `APNS_*`;
  - `.github/workflows/checks.yml`: zadanie `ios`, `tc-chart` uruchamia terminal i iOS;
  - skill `contract-sync`: kontrakty iOS.
- **Kontrakty**: iOS generuje własne kopie TS tym samym generatorem co pocket. Żaden kontrakt serwera się nie zmienia
  poza nowymi trasami urządzeń w `alerts`.
- **Kolejność wdrożenia**: Terraform `apply` operatora przed merge'em, który dopisuje `IOS_APPLICATION_ID`.
  Inaczej `deploy.sh` nie wstanie na pustej zmiennej.
- **Apple**: konto Apple Developer i zespół z AgenticEnglish. Klucz APNs `.p8` zespołu działa dla każdej jego aplikacji.
- `design.md` zawiera decyzje z alternatywami. `review.md` powstanie przy zamknięciu, bo zmiana jest ryzykowna (prawdziwe pieniądze, nowa zasada współdzielenia).
