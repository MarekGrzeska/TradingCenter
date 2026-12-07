## ADDED Requirements

### Requirement: Wartość formuły z ceny bieżącej

Narzędzie `formula_value` MUST przyjmować instrument, rozdzielczość i jedną formułę w języku strategii, a zwracać jej
wartość w ostatnim punkcie serii jako liczbę. Formuła logiczna MUST dawać 1 albo 0. Ostatnim punktem MUST być świeca
w budowie, gdy archiwum ją ma: cena, wskaźniki i każdy kontekst `@` MUST być wtedy liczone razem z ich świecami
w budowie (`strategies-language`). Gdy świecy w budowie nie ma (rynek zamknięty, brak notowań), ostatnim punktem MUST być
ostatnia zamknięta świeca. Odpowiedź MUST mówić, który to przypadek, oraz podawać chwilę ostatniego punktu i jego wiek
w sekundach. Wartość, której nie da się policzyć (za mało historii, brak liczby w ostatnim punkcie), MUST być pusta
i MUST mieć powód, a nie zero.

Narzędzie MUST odmówić, z problemami, ich kolumnami i podpowiedziami jak przy walidacji dokumentu, formuły z nazwą spoza
języka, ze stanem transakcji albo historią transakcji, z parametrem dokumentu albo zmienną dokumentu oraz formuły
sięgającej dalej wstecz niż nazwany sufit świec. Narzędzie MUST odmówić też instrumentu albo rozdzielczości, których
archiwum nie śledzi. Narzędzie MUST NOT niczego zapisywać i MUST być oznaczone jako tylko do odczytu.

#### Scenario: Odległość od EMA w trakcie godziny

- **WHEN** o 10:20 UTC agent woła `formula_value` dla US100, `HOUR` i `abs(close - ema(12))`
- **THEN** wartość MUST być liczona z ceny świecy H1 trwającej od 10:00 i EMA 12, w której ta świeca jest ostatnim punktem
- **AND** odpowiedź MUST mówić, że ostatni punkt jest świecą w budowie

#### Scenario: Formuła logiczna

- **WHEN** formuła brzmi `crosses_above(ema(12), ema(26))`
- **THEN** wartość MUST być 1 w punkcie przecięcia i 0 w pozostałych

#### Scenario: Formuła ze stanem transakcji

- **WHEN** formuła zawiera `entry_price`
- **THEN** narzędzie MUST odmówić z problemem wskazującym kolumnę tej nazwy

#### Scenario: Rynek zamknięty

- **WHEN** agent woła `formula_value` dla US100 w sobotę
- **THEN** wartość MUST pochodzić z ostatniej zamkniętej świecy, a odpowiedź MUST mówić, że świecy w budowie nie było

## MODIFIED Requirements

### Requirement: Powierzchnia narzędzi pakietu strategii

Pakiet MUST publikować narzędzia: `strategy_language` (opis języka), `list_strategies`, `read_strategy`,
`validate_strategy`, `draft_strategy`, `save_strategy`, `run_backtest`, `read_backtest`, `compare_runs`,
`delete_backtests`, `strategy_signal` i `formula_value`. Każde narzędzie MUST używać tej samej
logiki co odpowiadająca mu trasa REST, czyli tej samej walidacji i tych samych odmów, a odmowa MUST wracać do modelu jako
wynik z problemami, ich ścieżkami, kolumnami i podpowiedziami. `strategy_language` MUST powstawać z tego samego rejestru
i katalogu co `GET /language`. `read_strategy` MUST podawać dokument wskazanej albo ostatniej rewizji, jego streszczenie,
licznik prób i to, czy instrument ma profil kosztów. `read_backtest` MUST podawać stan, metryki, punkty odniesienia i
pochodzenie wyniku, ale MUST NOT oddawać modelowi krzywej kapitału ani pełnej listy transakcji. `read_backtest` i
`compare_runs` MUST odpowiadać na uruchomienie, którego nie ma, odmową, która mówi, że mogło zostać usunięte.

Serializowana powierzchnia narzędzi pakietu MUST mieścić się w nazwanym suficie znaków.

#### Scenario: Pakiet nieobecny

- **WHEN** proces działa bez `STRATEGIES_DATABASE_URL`
- **THEN** rozmowa MUST NOT dostać żadnego narzędzia strategii, a pozostałe narzędzia MUST działać jak dotąd

#### Scenario: Nowy wskaźnik w katalogu

- **WHEN** do katalogu archiwum dochodzi wskaźnik z wyjściem liniowym
- **THEN** `strategy_language` MUST go wymieniać bez zmiany kodu pakietu

#### Scenario: Odczyt usuniętego uruchomienia

- **WHEN** agent czyta przez `read_backtest` uruchomienie, które operator usunął
- **THEN** narzędzie MUST odmówić, mówiąc, że uruchomienia nie ma i mogło zostać usunięte

#### Scenario: Odczyt raportu nie niesie transakcji

- **WHEN** agent czyta przez `read_backtest` uruchomienie z czterdziestoma transakcjami
- **THEN** odpowiedź MUST NOT zawierać żadnej transakcji

### Requirement: Zespoły dostają tylko narzędzia strategii do odczytu

Wszystkie narzędzia pakietu MUST trafiać do rejestru rozmowy jako funkcje w procesie. Do rejestru zespołów MUST trafiać
wyłącznie `list_strategies`, `read_strategy` i `strategy_signal`; żadne narzędzie, które zapisuje rewizję albo szkic,
uruchamia, porównuje albo usuwa backtest, MUST NOT być dostępne agentowi zespołu. Do katalogu narzędzi, z którego czytają
reguły alertów, MUST trafiać wyłącznie `formula_value`; żadne inne narzędzie pakietu MUST NOT się w nim znaleźć.
Przez sieć pod `/strategies/mcp` narzędzia pakietu MUST być serwowane wyłącznie klientowi MCP operatora
(`operator-tool-access`). Gdy pakiet nie jest zamontowany, zespoły
MUST NOT dostać żadnego narzędzia strategii, a katalog alertów MUST NOT zawierać `formula_value`.

#### Scenario: Narzędzia dla agenta zespołu

- **WHEN** operator przydziela narzędzia agentowi w zespole
- **THEN** wśród dostępnych narzędzi MUST być `list_strategies`, `read_strategy` i `strategy_signal`
- **AND** MUST NOT być `save_strategy`, `draft_strategy`, `run_backtest`, `read_backtest`, `compare_runs` ani
  `delete_backtests`

#### Scenario: Pakiet nieobecny w zespołach

- **WHEN** proces działa bez `STRATEGIES_DATABASE_URL`
- **THEN** katalog narzędzi zespołów MUST NOT zawierać żadnego narzędzia strategii

#### Scenario: Katalog alertów

- **WHEN** terminal czyta katalog źródeł alertów przy zamontowanym pakiecie strategii
- **THEN** katalog MUST zawierać `formula_value` z polem liczbowym `value`
- **AND** MUST NOT zawierać `read_strategy` ani `strategy_signal`
