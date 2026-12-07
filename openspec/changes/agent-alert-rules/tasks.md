## 0. Przed startem

- [x] 0.1 Sprawdzić, że delty nie kolidują z nieodarchiwizowaną `ios-alert-rules` (żadne wymaganie nie jest ruszane przez obie; tu w `ios-alerts` tylko ADDED, więc kolejność archiwizacji jest dowolna)

## 1. Archiwum: świeca w budowie we wskaźnikach

- [x] 1.1 `include_forming` w żądaniu `POST /indicators/{symbol}` i oznaczenie dołożonej świecy w odpowiedzi (`market_data/contract.py`)
- [x] 1.2 Serwis wskaźników dokłada świecę z huba jako ostatni punkt, bez zapisu i poza pamięcią podręczną; test z hubem trzymającym świecę i bez niej
- [x] 1.3 Skill `contract-sync` (terminal, pocket, iOS)

## 2. Strategie: `formula_value`

- [x] 2.1 `archive.py`: odczyt świecy w budowie i wskaźników z `include_forming`
- [x] 2.2 Ewaluacja jednej formuły na żywo: konteksty z dołożoną świecą w budowie (dostępność „teraz”), wynik ostatniego punktu, logiczne jako 1/0, pusta wartość z powodem
- [x] 2.3 Odmowy: nazwa spoza języka, stan i historia transakcji, `p.*` i zmienne dokumentu, sufit świec wstecz, nieśledzona para — z kolumną i podpowiedzią
- [x] 2.4 Narzędzie `formula_value` (tylko do odczytu, schemat wyjścia z liczbowym `value`) w rejestrze rozmowy i na `/strategies/mcp`, poza `TEAM_TOOLS`; sufit znaków powierzchni dalej się mieści
- [x] 2.5 `build_alert_server` z samym `formula_value`; `workbench/app.py` podaje go do `AlertTools`; test katalogu alertów (jest `formula_value`, nie ma `read_strategy`)
- [x] 2.6 Golden test: `abs(close - ema(12))`, `(close - ema(20)) / atr(14)`, `crosses_above(ema(12), ema(26))` na serii z ustaloną świecą w budowie

## 3. Alerty: zapis, autor, próba odczytu

- [x] 3.1 Migracja `0007`: `updated_by`, `last_value`, `last_value_at`; spojrzenie zapisuje wartość w istniejącym `UPDATE`
- [x] 3.2 Wspólna funkcja zapisu (utwórz, zastąp, przełącz, usuń) z autorem; `routers/rules.py` przez nią z `operator`
- [x] 3.3 Próba odczytu w walidacji reguły wartości: `refused` → wada przy `source.arguments`, `unavailable` przepuszcza; wartość w odpowiedzi; szkic używa tej samej ścieżki
- [x] 3.4 `RuleOut` i `alert_rules`: `updated_by`, `last_value`, `last_value_at`; `contract-sync`
- [x] 3.5 Narzędzia `create_alert_rule`, `replace_alert_rule`, `switch_alert_rule`, `delete_alert_rule` (nazwa musi się zgadzać) z adnotacjami zapisu i destrukcji; `next_step` w `propose_alert_change` wskazuje `replace_alert_rule`
- [x] 3.6 Push o zapisie agenta po zatwierdzeniu transakcji, z wynikiem w odpowiedzi narzędzia; brak APNs nie cofa zapisu
- [x] 3.7 `build_team_server` alertów bez narzędzi zapisu; `workbench/app.py:250` używa go dla zespołów
- [x] 3.8 Testy powierzchni: rozmowa ma siedem narzędzi, zespoły trzy (stary test „brak narzędzia zapisu” przepisany na rejestr zespołów); zapis narzędziem z wadą daje te same pola co REST
- [x] 3.9 Prompt szkicu: opis języka formuł z `formula_value` i przykłady odległości, ATR i przecięcia, gdy narzędzie jest w katalogu; wada „formuły niedostępne” bez niego
- [x] 3.10 `mcp_app.INSTRUCTIONS`, opisy narzędzi i README pakietu alertów oraz strategii (kto zapisuje, formuły na żywo)

## 4. Koszt

- [x] 4.1 Skill `db-cost-check` dla spojrzenia reguły z formułą (20 reguł, 30 s, M5 i H1, rozgrzewka EMA 200); minimum interwału dla `formula_value`, jeśli klasa wyjdzie powyżej C1

## 5. Terminal

- [x] 5.1 Znaczek „od agenta” z dymkiem (utworzenie / ostatni zapis) w wierszu reguły
- [x] 5.2 Reguła z formułą: instrument, rozdzielczość, formuła, porównanie, ostatnia wartość z wiekiem; formularz bez edycji formuły
- [x] 5.3 Testy: happy path, wartość przestarzała, reguła operatora bez znaczka

## 6. iPhone

- [x] 6.1 Znaczek i formuła z wartością na liście i w arkuszu; arkusz bez edycji formuły
- [x] 6.2 Link `tradingcenter://alerts/rules/{id}` otwiera arkusz reguły
- [x] 6.3 Testy Jest dla obu

## 8. Reguły względem rysunków

- [x] 8.1 `agent`: odczyt rysunku po identyfikatorze bez blokady; czysta funkcja miary (poziom, strefa, linia trendu przedłużona poza punkty) z testami jednostkowymi
- [x] 8.2 `agent`: narzędzie `drawing_distance(symbol, drawing_id)` z ceną z `get_last_price`; odmowy: brak rysunku, inny instrument, brak ceny
- [x] 8.3 `workbench/chart_tools.py`: `build_alert_server` z samym `drawing_distance` (tylko do odczytu, schemat wyjścia z liczbami); `AlertTools` składane w `lifespan` z pulą rozmowy; test katalogu alertów
- [x] 8.4 Alerty: opis `create_alert_rule` i `INSTRUCTIONS` z przykładem rysunku; prompt szkicu: `drawing_distance` tylko przy zmianie reguły, która je czyta
- [x] 8.5 Terminal i iPhone: opis reguły rysunku (instrument, rysunek N, pole, porównanie, próg); nowa reguła nie dostaje `drawing_distance`; testy
- [x] 8.6 `db-cost-check` dla odczytu rysunku po kluczu; `review.md` uzupełniony

## 7. Zamknięcie

- [ ] 7.1 Lokalnie z dev stackiem: agent zakłada regułę „US100 H1 w 20 pkt od EMA 12”, przychodzi push, terminal pokazuje znaczek i wartość
- [x] 7.2 `review.md`
