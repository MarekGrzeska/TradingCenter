## ADDED Requirements

### Requirement: Rozmowa i Claude Code zapisują reguły narzędziami, zespoły je tylko czytają

Powierzchnia narzędziowa rozmowy i MCP pakietu MUST zawierać: narzędzie wyliczające reguły z ich stanem, narzędzie
czytające ostatnie odpalenia, narzędzie proponujące zmianę oraz narzędzia, które tworzą regułę, zastępują ją w całości,
włączają albo wyłączają ją i usuwają ją (`alerts-rules`). Narzędzie tworzące i zastępujące MUST przyjmować regułę w tym
samym kształcie co zapis przez REST. Narzędzia zapisujące MUST być oznaczone jako zapisujące, a usuwające jako
destrukcyjne. Rejestr zespołów MUST dostać wyłącznie narzędzia czytające i narzędzie proponujące zmianę.

#### Scenario: Operator pyta, czemu nie dostał alertu

- **WHEN** operator pyta w rozmowie, dlaczego nie przyszedł alert o EURUSD
- **THEN** model MUST móc odczytać historię odpaleń tej reguły z powodami pominięć i niedostępności

#### Scenario: Agent zastępuje regułę propozycją

- **WHEN** agent dostaje z narzędzia proponującego regułę po zmianie i przekazuje ją narzędziu zastępującemu
- **THEN** reguła MUST zostać zapisana w tym kształcie, z autorem ostatniego zapisu `agent`

### Requirement: Reguła na liście niesie autorów i ostatnią odczytaną wartość

Reguła w odpowiedziach kontraktu REST i narzędzia wyliczającego reguły MUST nieść autora utworzenia, autora ostatniego
zapisu oraz, dla reguły wartości, ostatnią odczytaną liczbę z chwilą jej odczytu. Spojrzenie, które nie odczytało liczby,
MUST NOT zerować ostatniej odczytanej wartości, ale MUST zostawić chwilę jej odczytu, żeby dało się poznać jej wiek.

#### Scenario: Wartość formuły na liście

- **WHEN** reguła z formułą odległości od EMA odczytała przed chwilą 23,4
- **THEN** lista reguł MUST pokazywać przy niej 23,4 z chwilą odczytu

## MODIFIED Requirements

### Requirement: Rozmowa może zapytać, co zmiana zrobiłaby z regułą

Powierzchnia narzędziowa MUST zawierać narzędzie, które dla istniejącej reguły i zmiany opisanej słowami zwraca regułę w
postaci po zmianie, z powodami, dla których nie zadziała. Narzędzie MUST NOT zapisywać ani zmieniać żadnej reguły i MUST
mówić w odpowiedzi, że reguła nie została zmieniona i że można ją zapisać narzędziem zastępującym regułę. Zużycie tokenów
MUST wchodzić w ten sam dobowy sufit co szkice z terminala. Narzędzie MUST NOT być oznaczone jako tylko do odczytu.

#### Scenario: Operator prosi o podniesienie progu

- **WHEN** operator mówi w rozmowie „podnieś próg reguły 4 do 1,12”, a agent woła narzędzie
- **THEN** odpowiedź MUST zawierać regułę z progiem 1,12 i resztą bez zmian
- **AND** reguła w bazie MUST pozostać z dotychczasowym progiem

#### Scenario: Reguły nie ma

- **WHEN** agent woła narzędzie z identyfikatorem, którego nie ma
- **THEN** MUST dostać odmowę „nie ma takiej reguły”, a model MUST NOT zostać zapytany

## REMOVED Requirements

### Requirement: Rozmowa widzi reguły i odpalenia, nie zmienia ich

**Reason**: Rozmowa i Claude Code zapisują teraz reguły narzędziami (`alerts-rules`).
**Migration**: Zastępuje je wymaganie „Rozmowa i Claude Code zapisują reguły narzędziami, zespoły je tylko czytają”, które
zachowuje scenariusz o historii odpaleń.
