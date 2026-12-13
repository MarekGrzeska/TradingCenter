## Why

Login capital.com konta realnego ma kilka kont, a terminal i aplikacja na iPhonie pokazują tylko jedno — to, na którym
system handluje (`LIVE_ACCOUNT_ID`). Operator chce widzieć na zakładce konta stan wszystkich swoich kont realnych: saldo,
pozycje i zlecenia oczekujące, także tych, którymi system nie handluje. Dziś brama konta realnego odmawia każdego
żądania wskazującego inne konto, także odczytu, a aplikacja iOS w buildzie operatora w ogóle nie zna adresu bramy konta
realnego.

## What Changes

- Brama konta realnego wylicza na życzenie wszystkie konta loginu realnego (`GET /accounts?all=true`), a konto, na którym
  handluje, oznacza jako aktywne. Bez parametru odpowiedź pozostaje taka jak dziś — jedno przypięte konto — więc serwer
  narzędzi konta realnego, rozmowa i zespoły nie widzą innych kont i nie mogą ich wybrać.
- Brama konta realnego pozwala **odczytać** pozycje i zlecenia oczekujące innego konta loginu realnego, wskazanego w
  `X-Capital-Account` (osobna sesja z puli, jak na demo). Każdy **zapis** wskazujący inne konto dalej jest odmową przed
  dostawcą — zlecenie, zamknięcie, zmiana stopów, anulowanie i zamknięcie wszystkiego.
- Terminal: sekcja konta realnego pokazuje listę kont realnych; operator wybiera konto do podglądu pozycji i zleceń.
  Zamknięcie wszystkiego dotyczy wyłącznie konta, na którym system handluje, i jest oferowane tylko przy nim.
- iOS: to samo w zakładce Konto (lista kont live, podgląd wybranego, zamknięcie wszystkiego tylko na przypiętym); build
  operatora dostaje adres bramy konta realnego (`EXPO_PUBLIC_LIVE_GATEWAY_URL`, plik lokalny, poza gitem).
- Kontrakt bramy: nowy parametr zapytania w OpenAPI, więc odświeżona migawka w `trading-mcp`.

## Capabilities

### New Capabilities

Brak.

### Modified Capabilities

- `capital-live-account`: proces konta realnego dalej handluje jednym kontem, ale odczyt obejmuje wszystkie konta loginu
  realnego, na wyraźne życzenie wołającego.
- `terminal-accounts`: sekcja konta realnego pokazuje wszystkie konta realne, a zamknięcie wszystkiego tylko przy koncie,
  którym system handluje.

Wymaganie iOS (`ios-accounts`) żyje jeszcze w otwartej zmianie `ios-app` jako ADDED — jego tekst poprawiam w miejscu, w
tamtej zmianie, zamiast delty tutaj, której nie byłoby do czego przyłożyć przed archiwizacją `ios-app`.

## Impact

- `modules/capital-gateway`: `pool.py` (sesja odczytu na innym koncie realnym), `app.py` (`/accounts?all=true`,
  zależność odczytu dla `GET /positions` i `GET /working-orders`), testy.
- `modules/trading-mcp`: odświeżona migawka OpenAPI bramy (bez zmiany narzędzi).
- `modules/terminal`: `accounts/liveAccountApi.ts`, `accounts/LiveAccountSection.tsx` i test.
- `modules/ios`: `accounts/api.ts`, `accounts/useAccounts.ts`, `screens/AccountScreen.tsx`, `.env.local` operatora; nowy
  build Release.
- Budżet zapytań: login realny ma własny budżet 10 req/s; podgląd innego konta to te same trzy odczyty co dziś, plus jedno
  logowanie sesji przy pierwszym podglądzie.
- Bez zmian: infrastruktura, Caddy, listy wołających, narzędzia `trading-mcp`, zespoły.
