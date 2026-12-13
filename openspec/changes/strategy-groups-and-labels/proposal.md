## Why

Strategii jest ponad 70 i przybywa ich z każdą sesją badań, a lista w terminalu umie je tylko podzielić na instrument i
interwał i przeszukać po nazwie. Nie da się powiedzieć, które należą do jednego tematu (FOMC, poranek Europy), które są
odrzucone, a które czekają na obserwację, ani skąd strategia się wzięła. Nocne laboratorium strategii
(`docs/laboratorium-strategii-plan.html`, zmiana `strategy-lab`) dołoży kilka strategii co noc; bez etykiet lista
przestanie być czytelna w ciągu tygodni.

## What Changes

- **Etykiety na strategii, poza dokumentem.** Grupa (jedna), stan (jeden z siedmiu), tagi (wiele). Zmiana etykiety nie
  tworzy rewizji i nie jest próbą. Stan jest opisem dla operatora i niczego nie uruchamia.
- **Pochodzenie strategii.** Operator, agent albo automatyzacja (z nazwą i numerem biegu), ustawiane przy założeniu i
  niezmienne. Istniejące strategie dostają je z autora pierwszej rewizji.
- **REST.** Lista strategii niesie etykiety, pochodzenie, datę założenia i główne liczby ostatniego zakończonego
  uruchomienia, i daje się zawężać. Jedna trasa ustawia etykiety jednej albo wielu strategii naraz.
- **Narzędzia.** Nowe `label_strategy` dla rozmowy i dla Claude Code operatora; `list_strategies` przyjmuje filtry,
  ma sufit pozycji i podaje grupy będące w użyciu, żeby jedna kategoria miała jedną nazwę. Zespoły dalej dostają tylko
  odczyt.
- **Terminal, zakładka Strategies.** Grupowanie według wyboru (grupa, stan, instrument, interwał, pochodzenie, tag),
  zwijane sekcje z licznikami, sortowanie w sekcjach i sortowanie sekcji, filtry, ukrywanie odrzuconych, edycja etykiet
  jednej strategii i wielu zaznaczonych.
- **Terminal, zakładka Backtests.** Lista wszystkich uruchomień przyjmuje te same filtry etykiet.
- **Jednorazowo:** agent proponuje etykiety dla istniejących strategii, operator zatwierdza.

Bez `review.md` na tym etapie — powstaje po wdrożeniu, jak w każdej zmianie.

## Capabilities

### New Capabilities

Brak.

### Modified Capabilities

- `strategies-documents`: strategia niesie etykiety poza dokumentem i pamięta pochodzenie.
- `strategies-api`: lista z etykietami, pochodzeniem i wynikiem ostatniego uruchomienia; filtry; trasa etykiet.
- `strategies-tools`: narzędzie etykiet; lista strategii zawężana, z sufitem i z grupami w użyciu.
- `terminal-strategies`: grupowanie, sortowanie, filtry i edycja etykiet w Strategies; filtry etykiet w Backtests.

## Impact

- `modules/workbench/strategies/`: migracja (kolumny etykiet i pochodzenia na `strategies`, uzupełnienie pochodzenia),
  `store.py`, `contract.py`, `routers/`, `tools/authoring.py`. Zapytanie listy z ostatnim uruchomieniem —
  `db-cost-check`.
- Kontrakt strategii się zmienia: regeneracja kontraktów terminala i aplikacji iOS (`contract-sync`). Ekranów iOS
  zmiana nie dotyka.
- `modules/terminal/src/strategies/`: `order.ts`, `StrategyList.tsx`, `StrategiesView.tsx`, `RunFilters.tsx`, nowy
  panel etykiet.
- Prompt agenta (łańcuch `agent`): kiedy ustawiać etykiety i że nazwę grupy bierze się z istniejących.
- Sufit powierzchni narzędzi pakietu strategii: jedno narzędzie więcej i dłuższy opis listy.
- Zasady nośne bez zmian. Bez zmian w `infra/` i w wdrożeniu poza migracją, którą proces wykonuje sam.
