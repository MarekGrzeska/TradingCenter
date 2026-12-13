## Context

Brama konta realnego (`gateway-live`) stoi na jednym `LIVE_ACCOUNT_ID` (decyzja D4 zmiany `live-account-trading`):
sesja domyślna jest na nim przypięta, `GET /accounts` filtruje listę loginu do tego konta, a pula sesji odmawia każdego
`X-Capital-Account` innego niż przypięte — dla odczytu i zapisu jednakowo. Ta sama zależność (`account_adapter`)
obsługuje odczyty (`GET /positions`, `GET /working-orders`) i zapisy. Przeglądarki (terminal, iOS) sięgają wyłącznie po
ścieżki rachunku z `BROWSER_PATHS`; zapisy na koncie realnym z przeglądarki ogranicza wymaganie „Operator zamyka
wszystko jednym wywołaniem”. Pole `active` konta wynika z sesji, która je wylicza, a sesja domyślna stoi na koncie
przypiętym — więc w liście wszystkich kont `active` już dziś oznaczałoby konto, którym system handluje.

## Goals / Non-Goals

**Goals:**
- Odczyt wszystkich kont realnych dla ekranów, bez żadnej nowej drogi zapisu na koncie innym niż przypięte.
- Serwer narzędzi konta realnego, rozmowa i zespoły widzą dokładnie to, co dziś.

**Non-Goals:**
- Handel na drugim koncie realnym (to nadal druga para procesów, D4 poprzedniej zmiany).
- Zamknięcie wszystkiego na koncie, którym system nie handluje — operator robi to w aplikacji dostawcy.
- Pokazywanie kont realnych w narzędziach MCP.

## Decisions

### D1. Wszystkie konta na życzenie (`?all=true`), domyślnie jedno

`GET /accounts` bez parametru zwraca to co dziś; `?all=true` zwraca całą listę loginu, z `active` na koncie przypiętym.
Odrzucone: (a) zawsze cała lista — `trading-mcp-live` przekazuje ją narzędziu `list_accounts`, więc model i zespoły
zobaczyłyby konta, których wybór kończy się odmową dopiero przy zleceniu (dokładnie to, przed czym ostrzega komentarz
przy dzisiejszym filtrze); (b) osobna trasa `/accounts/all` — druga ścieżka w `_LIVE_ROUTES` i `BROWSER_PATHS` dla tej
samej odpowiedzi, a różnica jest parametrem zapytania, nie zasobem. Na demo parametr nie zmienia niczego (demo zawsze
zwraca całą listę), więc klienci nie muszą wiedzieć, z którą bramą mówią.

### D2. Odczyt innego konta przez sesję z puli; zapis rozpoznany po zależności, nie po metodzie HTTP w puli

Pula dostaje rozróżnienie odczyt/zapis w `for_account`: na koncie realnym odczyt innego konta tworzy (lub bierze) sesję
z puli stojącą na tym koncie — tą samą drogą, którą demo robi od października, z weryfikacją, że dostawca konto wylicza.
Zapis z innym kontem jest odmową jak dziś. W `app.py` dwie zależności: `account_adapter` (zapis, bez zmian) i
`account_reader` (odczyt) używana tylko przez `GET /positions` i `GET /working-orders`. Odrzucone: (a) przełączanie
sesji domyślnej na czas odczytu — między przełączeniem a powrotem zlecenie zespołu trafiłoby na złe konto; (b)
rozróżnianie w puli po metodzie żądania — pula nie zna żądania, a wpuszczenie `request` do puli rozmyłoby jej jedyne
zadanie. Test trzyma regułę od strony zewnętrznej: każda trasa zapisu bramy realnej z innym kontem w nagłówku jest
odmową bez żądania do dostawcy.

### D3. Zamknięcie wszystkiego tylko przy koncie, którym system handluje

Ekrany oferują „zamknij wszystko” wyłącznie przy podglądzie konta przypiętego i wołają je bez nagłówka konta. Odrzucone:
zamykanie wszystkiego na dowolnym koncie realnym — wymagałoby drugiej drogi zapisu na kontach, których brama nie ma
pilnować, a konta te prowadzi operator sam, w aplikacji dostawcy.

### D4. Wymaganie iOS poprawione w otwartej zmianie `ios-app`

`ios-accounts` istnieje dziś tylko jako ADDED w `openspec/changes/ios-app`. Delta MODIFIED tutaj nie miałaby do czego się
przyłożyć, dopóki `ios-app` nie jest zarchiwizowana, więc tekst wymagania („Konto live MUST być pokazywane osobno”)
poprawiam w miejscu, w tamtej zmianie, a tutaj tylko o tym mówię. Odrzucone: czekanie z iOS na archiwizację `ios-app`.

## Risks / Trade-offs

- [Druga sesja na loginie realnym] → sesje dostawcy współistnieją (pomiar 28.10 na demo, sesja strumienia na demo od
  miesięcy); sesja przypięta jest po każdym odnowieniu stawiana z powrotem na swoim koncie, więc sesja odczytu jej nie
  przesuwa. Pierwszy podgląd innego konta to jedno logowanie (bramka 1/s).
- [Budżet 10 req/s loginu realnego] → podgląd innego konta zastępuje, a nie dokłada odczyty: terminal co 5 s i iOS co
  10 s czytają listę oraz pozycje i zlecenia jednego konta naraz, jak dziś.
- [Pomyłka konta na ekranie] → konto, którym system handluje, oznaczone tekstem; podgląd innego konta mówi, że system nim
  nie handluje, i nie ma przycisku zapisu.

## Migration Plan

Brama i ekrany wchodzą jednym wdrożeniem; stary terminal z nową bramą działa jak dziś (bez parametru). Wycofanie to
poprzednie obrazy — nic nie zostaje w bazie. iOS: `EXPO_PUBLIC_LIVE_GATEWAY_URL` w `.env.local` i build Release.
