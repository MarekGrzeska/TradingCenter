## Context

Reguła wartości to dziś „narzędzie tylko do odczytu + argumenty + ścieżka do liczby + porównanie + próg”, sprawdzana co
`poll_interval_seconds` i odpalająca na przejściu z „nie” na „tak” (`alerts/conditions.py`). Narzędzia, z których reguła
czyta, składa w procesie `workbench/alert_tools.py` (`AlertTools`) z serwerów archiwów. Pakiet strategii jest z tego
katalogu celowo wyłączony. Pakiet strategii ma własny język formuł (`strategies/formula.py`, parsowany przez `ast`,
nigdy wykonywany) i czyta archiwum przez REST w procesie (`strategies/archive.py`). Wskaźniki liczy archiwum
(`POST /indicators/{symbol}`), wyłącznie na świecach zamkniętych. Świeca w budowie żyje tylko w pamięci huba archiwum
(`GET /candles/{symbol}/forming`). Reguła ma już kolumnę `created_by`, zawsze z wartością `operator`.

## Goals / Non-Goals

**Goals:**
- Jedna ścieżka zapisu reguły dla REST i narzędzi, różniąca się wyłącznie autorem.
- Alerty cenowe względem wskaźników oraz rysunków (poziomów, stref, linii trendu) bez nowego rodzaju źródła w pakiecie
  alertów.

**Non-Goals:**
- Zapis reguł przez zespoły i reguła oczekująca na zatwierdzenie. Operator wybrał zapis od razu, tylko dla rozmowy
  i Claude Code.
- Edytor formuły w terminalu i na telefonie.
- `formula_value` w rejestrze zespołów. Zespoły mogą je dostać później jako osobną decyzję.
- Wartość bezwzględna, procent czy przecięcie jako nowe porównania reguły. To wszystko wyraża formuła.

## Decisions

**D1. Formuła jest narzędziem pakietu strategii, a nie nowym źródłem reguły.** `formula_value` zwraca `{value, forming,
at, age_seconds, notes}`, a reguła wartości obserwuje je jak każde inne narzędzie (`field_path = "value"`). Pakiet
alertów nie zmienia modelu reguły, zegara ani decyzji o odpaleniu. Kontekst do szablonu (`{symbol}`, `{resolution}`,
`{formula}`) daje dzisiejszy mechanizm slotów z argumentów.
- Rozważone: trzeci rodzaj źródła `formula` w pakiecie alertów. Pakiet musiałby importować język strategii, czego
  zabrania test warstw, albo mieć drugi język do utrzymania i opisywania modelowi. Odrzucone.
- Rozważone: własny, prostszy język w alertach. Odrzucone przez operatora: dwa języki zamiast jednego.

**D2. Cena bieżąca przez `include_forming` w archiwum, nie przez liczenie wskaźników poza nim.** `formula_value` dla każdego
kontekstu `(instrument, rozdzielczość)` czyta zamknięte świece rozgrzewki, dokłada świecę w budowie z
`GET /candles/{symbol}/forming` i prosi archiwum o wskaźniki z `include_forming: true`. Ewaluator strategii liczy formułę
wektorowo jak w backteście, a wynikiem jest ostatni element. Dostępność punktu w budowie to „teraz”, więc dopasowanie
kontekstów `@` widzi go bez zmiany reguły „nie z przyszłości” w backteście.
- Rozważone: jeden krok rekurencji SMA/EMA po stronie wołającego, jak na wykresie (`tc-chart/liveTail.ts`). Działa tylko
  dla średnich, a operator chce dowolnych wskaźników (ATR, pasma). Odrzucone.
- Rozważone: liczenie wskaźników w pakiecie strategii. Duplikuje katalog archiwum i jego golden file. Odrzucone.
- Konsekwencja: `include_forming` to zmiana kontraktu archiwum (`market_data/contract.py`), więc potrzebny jest
  `contract-sync`.

**D3. Jedna funkcja zapisu z autorem.** Trasa REST i narzędzie wołają tę samą funkcję zapisu (walidacja, próba odczytu,
zapis, `updated_by`). Autora wyznacza wejście: REST to zawsze `operator`, bo trasy przyjmują wyłącznie aplikacje
operatora, a narzędzie to zawsze `agent`. Nie rozróżniamy rozmowy od Claude Code: oba są agentami tego samego operatora,
a ślad zapisu przez MCP i tak zostaje w logu narzędzi. Narzędzia: `create_alert_rule(rule)`,
`replace_alert_rule(rule_id, rule)`, `switch_alert_rule(rule_id, enabled)`, `delete_alert_rule(rule_id, name)`.
`replace` przyjmuje całą regułę, więc wynik `propose_alert_change` przechodzi do niego bez przepisywania.
- Rozważone: narzędzie `patch` z pojedynczymi polami. Agent musiałby wiedzieć, które pola reguła ma, i powstałaby druga
  walidacja. Odrzucone.

**D4. Zespoły dostają osobny serwer alertów bez narzędzi zapisu**, tak jak pakiet strategii (`build_team_server`, usunięcie
narzędzi spoza listy po rejestracji). Rozmowa i `/alerts/mcp` dostają serwer pełny. Test warstw nie zmienia się.
Test powierzchni sprawdza listę zespołów jawnie.

**D5. Próba odczytu przy zapisie jest ogólna, nie dotyczy tylko formuł.** Każda reguła wartości po walidacji schematów jest
raz odczytywana przez `ToolSource.call`. `refused` blokuje zapis, a `unavailable` i brak liczby go nie blokują.
- Rozważone: walidacja samej formuły trasą strategii. Nie złapałaby nieśledzonego instrumentu w `get_last_price` ani
  w `compute_indicators`, a próba odczytu łapie oba przypadki za cenę jednego wywołania przy zapisie.

**D6. Push o zapisie agenta nie jest odpaleniem.** Idzie tym samym nadawcą APNs na urządzenia z `devices`, po zatwierdzeniu
transakcji zapisu, z krótkim limitem czasu. Nie tworzy wiersza w `fires`, nie wchodzi w godzinny sufit i nie ma ponowień.
Wynik trafia do odpowiedzi narzędzia. Link: `tradingcenter://alerts/rules/{id}`.
- Rozważone: zapis jako odpalenie syntetycznej reguły. Dałoby historię i ponowienia, ale wymieszałoby z historią
  alertów coś, co jest raportem z czynności agenta. Odrzucone.

**D7. Ostatnia wartość idzie w tym samym `UPDATE`, który spojrzenie już wykonuje** (`last_value`, `last_value_at`,
migracja `0007` razem z `updated_by`). Spojrzenie bez liczby zostawia obie kolumny. Koszt C0, bez nowego zapytania.

**D8. Reguła względem rysunku czyta `drawing_distance(symbol, drawing_id)` z pakietu `agent`, który rysunki posiada.**
Pakiet alertów nie zna rysunków i nie może importować `agent` (test warstw), więc tak jak przy `formula_value` dostaje
kolejne narzędzie tylko do odczytu w katalogu `AlertTools`. Narzędzie czyta rysunek z bazy rozmowy jednym zapytaniem
po kluczu głównym, a cenę bieżącą bierze z `get_last_price` archiwum (świeca w budowie z huba, w pamięci). Liczby
(`distance`, `abs_distance`, `distance_pct`, `above`, `below`, `inside`) wystarczają do każdego porównania, a przebicie
to przejście `above` z 0 na 1, które zegar już wykrywa. `symbol` w argumentach sprawdza, że identyfikator należy do
instrumentu, z tego samego powodu, dla którego usunięcie reguły wymaga nazwy. Serwer FastMCP składa assembly
(`workbench/chart_tools.py`), bo pula bazy rozmowy istnieje dopiero w `lifespan`. `AlertTools` powstaje więc w tym
samym `async with`, przed pakietem alertów.
- Rozważone: rysunek jako funkcja języka formuł (`level(12)`). Pakiet strategii musiałby czytać bazę rozmowy, czyli
  łamać granicę, którą test warstw trzyma. Odrzucone.
- Rozważone: odległość w ATR od rysunku. Nie teraz, bo to osobna liczba z archiwum wskaźników. Formuła wyraża ATR, ale
  rysunku nie zna. Zapisane jako późniejsze rozszerzenie.
- Szkic ze zdania nie zna identyfikatorów rysunków, więc reguły na rysunkach zakłada agent rozmowy, który ma
  `list_chart_drawings`. Prompt szkicu mówi, żeby `drawing_distance` używać tylko przy zmianie reguły, która je już
  czyta.
- Wycena (`db-cost-check`, 7.12.2026): na jedno spojrzenie przypada jeden odczyt `chart_drawings` po kluczu głównym
  (`Index Scan using chart_drawings_pkey`, 4–6 stron, poniżej 1 ms) i `get_last_price` (świeca z huba w pamięci oraz
  odczyt małej tabeli śledzonych par). Klasa C1, niezależna od liczby rysunków, więc zostaje bez osobnego minimum.

## Risks / Trade-offs

- [Wstrzyknięta instrukcja w rozmowie, np. z wklejonego tekstu albo transkrypcji czytanej narzędziem, zmienia albo
  usuwa regułę operatora] → push po każdym zapisie agenta, znaczek na liście, usunięcie wymaga nazwy reguły, adresaci
  ograniczeni do powiązanych przez operatora. Zostaje ryzyko usunięcia bez kosza: operator przyjął je, wybierając
  „wszystkie reguły”.
- [ATR i pasma na świecy w budowie zaniżają jej zakres, więc wartość może się cofnąć przed zamknięciem] → odpowiedź
  `formula_value` mówi `forming`, a reguła odpala na przejściu i ma czas martwy. To cena wyboru ceny bieżącej.
- [Koszt: reguła z formułą przy każdym spojrzeniu czyta świece rozgrzewki dla każdego kontekstu i liczy wskaźniki] →
  sufit świec wstecz w `formula_value`, wycena skillem `db-cost-check` na danych wielkości produkcyjnej przed scaleniem.
  Jeśli 20 reguł co 30 s wyjdzie powyżej C1, dochodzi osobne minimum interwału dla `formula_value`
  (`ALERTS_FORMULA_MIN_INTERVAL_SECONDS`).
  **Wycena (7.12.2026, `db-cost-check`):** wyzwala zegar alertów, najczęściej co 30 s na regułę (`min_interval_seconds`),
  również bez operatora. Jedno spojrzenie to na kontekst dwa odczyty `candles` (świece i rozgrzewka wskaźnika), jeden
  `coverage_ranges`, jeden śledzonych par, a do tego istniejący `UPDATE rules`. Klasa **C2**: okno ma dolną granicę daty
  na kolumnie z indeksu i jest ograniczone `MAX_BARS_BACK`, nie głębokością archiwum. EXPLAIN na dev (115 tys. świec):
  `Bitmap Index Scan on candles_pkey` z pełnym `Index Cond`, M5 przy rozgrzewce EMA 200 (14 dni, 3100 wierszy) to 83
  strony i 4 ms, H1 (90 dni, 1566 wierszy) to 85 stron i 4 ms, pokrycie 1 strona. Koszt rośnie z liczbą wierszy w oknie,
  a nie z wielkością tabeli, bo indeks schodzi logarytmicznie, więc pomiar na dev obowiązuje też na produkcji. 20 reguł
  co 30 s z dwiema średnimi to około 40 spojrzeń na minutę × ~300 stron, czyli ~200 stron/s i ~10 ms pracy bazy na
  sekundę, poniżej 1% rdzenia. **Werdykt: zostaje bez osobnego minimum interwału**, choć klasa wyszła powyżej
  C1, co plan zapowiadał jako próg. Na zegarze nie wolno C3, a C2 ograniczone sufitem okna kosztuje tu poniżej 1% rdzenia.
  Globalne 30 s i `MAX_BARS_BACK` wystarczają.
- [Próba odczytu przy zapisie odrzuci regułę, którą dziś przyjmujemy, np. `get_last_price` na nieśledzonej parze] →
  zamierzone: taka reguła milczy zawsze. Istniejących reguł zmiana nie dotyczy, sprawdzany jest tylko nowy zapis.
- [Kolejność archiwizacji: `ios-alert-rules` nie jest zarchiwizowana, a ta zmiana dopisuje wymaganie do `ios-alerts`]
  → obie zmiany nie ruszają tego samego wymagania, a tu w `ios-alerts` są tylko ADDED, więc kolejność jest dowolna.

## Migration Plan

Migracja `0007` jest addytywna: `updated_by text NOT NULL DEFAULT 'operator'`, `last_value double precision`,
`last_value_at timestamptz`. Pakiet uruchamia ją sam pod swoją blokadą (8120). Bez kroku operatora. Wycofanie
poprzedniego obrazu działa, bo stary kod nie czyta nowych kolumn. Kontrakty terminala, pocket i iOS regeneruje
`contract-sync` w tej samej gałęzi.
