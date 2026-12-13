## ADDED Requirements

### Requirement: Agent ustawia etykiety na prośbę operatora

Pakiet MUST publikować narzędzie `label_strategy`, które ustawia grupę, stan i tagi jednej albo wielu strategii tą samą
logiką i z tymi samymi odmowami co trasa etykiet REST. Opis narzędzia MUST mówić, że etykiety ustawia się na prośbę
operatora i że nazwę grupy bierze się z grup już używanych. Narzędzie MUST NOT tworzyć rewizji ani próby. Narzędzie MUST
trafiać do rejestru rozmowy i MUST NOT trafiać do rejestru zespołów.

#### Scenario: Operator prosi o oznaczenie odrzuconych

- **WHEN** operator prosi agenta o oznaczenie trzech strategii jako odrzucone
- **THEN** po wywołaniu narzędzia każda z trzech MUST mieć stan `rejected`, a ich rewizje i liczniki prób MUST pozostać
  bez zmian

#### Scenario: Zespół

- **WHEN** operator przydziela narzędzia agentowi w zespole
- **THEN** `label_strategy` MUST NOT być wśród dostępnych narzędzi

### Requirement: Lista strategii w narzędziach jest zawężana i mówi, jakie grupy są w użyciu

`list_strategies` MUST przyjmować te same filtry co lista REST i MUST nieść w każdej pozycji grupę, stan, tagi i
pochodzenie. Odpowiedź MUST zawierać najwyżej tyle pozycji, ile wynosi sufit (domyślnie 100, ustawiany parametrem do
nazwanego maksimum), a gdy pasujących strategii jest więcej, MUST podać ich liczbę i powiedzieć, że lista jest ucięta.
Odpowiedź MUST podawać grupy będące w użyciu, każdą z liczbą strategii, niezależnie od filtrów.

#### Scenario: Agent szuka strategii z jednej grupy

- **WHEN** agent woła `list_strategies` z grupą `Laboratorium` i stanem `candidate`
- **THEN** odpowiedź MUST zawierać wyłącznie strategie z tej grupy w tym stanie

#### Scenario: Więcej strategii niż sufit

- **WHEN** filtr pasuje do 240 strategii, a sufit wynosi 100
- **THEN** odpowiedź MUST zawierać 100 pozycji, liczbę 240 i informację, że lista jest ucięta

#### Scenario: Agent nazywa grupę

- **WHEN** istnieje grupa `Poranek Europy` z ośmioma strategiami, a agent woła `list_strategies` z filtrem innej grupy
- **THEN** odpowiedź MUST wymieniać `Poranek Europy` z liczbą 8 wśród grup w użyciu
