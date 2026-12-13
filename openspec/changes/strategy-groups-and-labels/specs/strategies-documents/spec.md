## ADDED Requirements

### Requirement: Strategia niesie etykiety poza dokumentem

Strategia MUST nieść trzy etykiety, które nie są częścią dokumentu: grupę (najwyżej jedna, do 60 znaków), stan (dokładnie
jeden z `new`, `research`, `watch`, `candidate`, `demo`, `live`, `rejected`) i tagi (najwyżej 12, każdy od 1 do 32
znaków). Nowa strategia MUST dostać stan `new`, brak grupy i brak tagów, chyba że zapis podaje inne. Tag MUST być
zapisywany małymi literami, bez spacji na brzegach, i MUST NOT powtarzać się na jednej strategii. Dwie nazwy grupy
różniące się tylko wielkością liter MUST być tą samą grupą. Zmiana etykiet MUST NOT tworzyć rewizji, zmieniać hasha
treści ani licznika prób. Zarchiwizowana strategia MUST zachować etykiety. Stan jest opisem dla operatora: pakiet MUST
NOT wiązać z żadną jego wartością jakiegokolwiek działania.

#### Scenario: Zmiana stanu

- **WHEN** operator zmienia stan strategii o trzech rewizjach i pięciu próbach z `research` na `rejected`
- **THEN** strategia MUST mieć stan `rejected`
- **AND** MUST dalej mieć trzy rewizje i pięć prób

#### Scenario: Trzynasty tag

- **WHEN** zapis etykiet dałby strategii trzynaście tagów
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym sufit, a etykiety MUST pozostać bez zmian

#### Scenario: Tag wielkimi literami

- **WHEN** zapis dodaje tag ` Momentum ` strategii, która ma już tag `momentum`
- **THEN** strategia MUST mieć jeden tag `momentum`

#### Scenario: Nieznany stan

- **WHEN** zapis podaje stan spoza listy
- **THEN** zapis MUST zostać odrzucony z listą dozwolonych stanów

### Requirement: Strategia pamięta pochodzenie

Strategia MUST nieść pochodzenie ustalone przy założeniu: `operator`, `agent` albo `automation`, a przy `automation`
także nazwę automatyzacji i numer biegu. Pochodzenie MUST NOT dać się zmienić żadną trasą ani narzędziem. Strategia
założona przed tą zmianą MUST mieć pochodzenie zgodne z autorem swojej pierwszej rewizji.

#### Scenario: Strategia założona przez agenta

- **WHEN** agent w rozmowie zapisuje nową strategię
- **THEN** jej pochodzenie MUST być `agent`, także po tym, jak operator zapisze kolejną rewizję

#### Scenario: Strategia sprzed zmiany

- **WHEN** strategia istniała przed tą zmianą, a jej pierwszą rewizję zapisał operator
- **THEN** jej pochodzenie MUST być `operator`
