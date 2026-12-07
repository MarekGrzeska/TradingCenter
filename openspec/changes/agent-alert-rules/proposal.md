## Why

Agent widzi reguły alertów i umie zaproponować zmianę, ale zapisać jej nie może, więc każdą propozycję operator
przepisuje ręcznie do formularza w terminalu albo na telefonie. Do tego reguła cenowa umie dziś porównać jedną liczbę
z jednego narzędzia ze stałym progiem. „Cena US100 na H1 w odległości 20 pkt od EMA 12”, „1,5 ATR nad EMA 20” albo
„EMA 12 przecięła EMA 26” nie dają się wyrazić. `compute_indicators` podaje co prawda `distance_from_price`, ale bez
wartości bezwzględnej, z zamknięcia ostatniej świecy i pod ścieżką, której ani formularz, ani szkic ze zdania nie znają.

## What Changes

- **BREAKING (wymaganie bezpieczeństwa):** odwracamy „Reguły zmienia tylko operator”. Narzędziami regułę tworzy,
  zmienia, włącza, wyłącza i usuwa rozmowa oraz Claude Code operatora (MCP `/alerts/mcp`). Dotyczy to każdej reguły,
  także założonej w terminalu czy na telefonie. Zapis działa od razu, bez zatwierdzania. Zespoły zostają przy odczycie
  i `propose_alert_change`, bo działają bez operatora i czytają obce teksty.
- Każda reguła mówi, kto ją założył (`created_by`, już jest) i kto ją ostatnio zmienił (`updated_by`, nowe). Terminal
  i iPhone pokazują znaczek „od agenta”. Każdy zapis agenta wysyła operatorowi push z nazwą reguły i tym, co się stało.
- Zapis reguły wartości robi jedną próbę odczytu. Gdy narzędzie odmówi (zła formuła, nieśledzony instrument), reguła
  zostaje odrzucona z powodem. To samo dotyczy szkicu.
- Pakiet strategii dostaje narzędzie tylko do odczytu `formula_value(symbol, resolution, formula)`, które liczy liczbę
  w języku formuł strategii **z ceny bieżącej**: do zamkniętych świec dokłada świecę w budowie. Narzędzie trafia do
  rozmowy i do katalogu, z którego czytają reguły alertów (jako jedyne narzędzie strategii). Reguła obserwuje je jak
  każde inne: pole `value`, porównanie, próg, odpalenie na przejściu z „nie” na „tak”.
- Archiwum na żądanie liczy wskaźniki razem ze świecą w budowie (`include_forming`). Domyślne zachowanie się nie
  zmienia, a backtest i `strategy_signal` dalej widzą wyłącznie świece zamknięte.
- Szkic ze zdania zna `formula_value`, więc „daj znać, gdy US100 na H1 zbliży się na 20 pkt do EMA 12” daje regułę
  z formułą.
- Terminal i iPhone pokazują w regule formułę i jej bieżącą wartość, ale nie dostają edytora formuły.
- Reguła może też obserwować cenę względem rysunku na wykresie: poziomu, strefy albo linii trendu. Pakiet `agent`,
  właściciel rysunków, publikuje katalogowi alertów narzędzie tylko do odczytu `drawing_distance(symbol, drawing_id)`.
  Narzędzie zwraca odległość ceny bieżącej od rysunku w punktach i procentach oraz to, czy cena jest nad rysunkiem, pod
  nim albo w strefie. Przebicie poziomu to przejście `above` z 0 na 1. Takie reguły zakłada agent, który czyta rysunki,
  a terminal i telefon pokazują instrument, numer rysunku i ostatnią wartość.

## Capabilities

### New Capabilities

### Modified Capabilities
- `alerts-rules`: reguły zmienia operator i agent rozmowy, zespoły nie; pochodzenie zapisu i push po zapisie agenta;
  zapis odrzuca regułę, której narzędzie odmawia.
- `alerts-api`: narzędzia zapisujące na powierzchni rozmowy i MCP, poza rejestrem zespołów; `updated_by` w regule.
- `alerts-drafts`: zdanie o cenie względem wskaźnika daje regułę z formułą.
- `strategies-tools`: nowe narzędzie `formula_value`; jedyne narzędzie strategii w katalogu alertów.
- `strategies-language`: wartość na żywo widzi świecę w budowie, backtest i sygnał nadal nie.
- `market-data-indicators`: obliczenie na żądanie obejmuje świecę w budowie.
- `agent-chart-drawings`: rysunek daje regule alertu odległość ceny (`drawing_distance`).
- `terminal-alerts`, `ios-alerts`: znaczek „od agenta”, formuła, reguła na rysunku i ostatnia wartość.
- `terminal-alerts`: znaczek pochodzenia, formuła i bieżąca wartość w regule.
- `ios-alerts`: to samo na telefonie. Ta zdolność powstaje w nieodarchiwizowanej zmianie `ios-alert-rules`; tu są
  wyłącznie wymagania ADDED, więc kolejność archiwizacji obu zmian jest dowolna.

## Impact

- `modules/workbench/alerts`: `tools/` (nowe narzędzia zapisu, osobny serwer dla zespołów), `routers/rules.py`
  i `store.py` (wspólna ścieżka zapisu z `updated_by`), migracja `0007`, próba odczytu w walidacji, push o zapisie
  agenta, prompt szkicu, `mcp_app.INSTRUCTIONS`, README.
- `modules/workbench/strategies`: `formula_value` (ewaluacja ostatniego punktu z dołożoną świecą w budowie),
  `archive.py` (świeca w budowie, wskaźniki z `include_forming`), `mcp_app` (serwer dla alertów z jednym narzędziem).
- `modules/workbench/market_data`: `contract.py` (`include_forming` w żądaniu, oznaczenie w odpowiedzi), serwis
  wskaźników. To zmiana kontraktu, więc potrzebny jest `contract-sync` dla terminala, pocket i iOS.
- `modules/workbench/workbench/app.py`: `AlertTools` dostaje serwer strategii z jednym narzędziem, a zespoły serwer
  alertów bez zapisu.
- `modules/terminal`, `modules/ios`: znaczek, formuła i wartość w liście i arkuszu reguły.
- Koszt: każda reguła z formułą przy każdym spojrzeniu czyta świece rozgrzewki i liczy wskaźniki. Przed scaleniem
  trzeba to wycenić skillem `db-cost-check`.
