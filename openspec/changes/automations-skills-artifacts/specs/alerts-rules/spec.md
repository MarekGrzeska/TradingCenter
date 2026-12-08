## ADDED Requirements

### Requirement: Reguła może uruchomić automatyzację

Reguła MAY nieść nazwę automatyzacji do uruchomienia i przepis na jej wejście: mapę pól wejścia na szablony z tymi
samymi miejscami do wypełnienia, których używa treść reguły. Reguła, która uruchamia automatyzację, MAY nie nieść ani
adresata Telegrama, ani powiadomienia push; reguła bez żadnego z trzech MUST zostać odrzucona. Zapis MUST sprawdzić,
że automatyzacja istnieje, że przepis wypełnia każde wymagane pole jej wejścia i że każde miejsce w przepisie istnieje
w źródle reguły; wada MUST być zgłoszona przy polu, którego dotyczy. Gdy pakiet automatyzacji nie jest zamontowany,
zapis reguły z automatyzacją MUST zostać odrzucony z tym powodem.

#### Scenario: Reguła tylko uruchamia

- **WHEN** operator zapisuje regułę zdarzenia z automatyzacją i przepisem na wejście, bez adresata i bez push
- **THEN** reguła MUST zostać zapisana jako włączona

#### Scenario: Przepis nie wypełnia wymaganego pola

- **WHEN** wejście automatyzacji wymaga pola `url`, a przepis reguły go nie podaje
- **THEN** zapis MUST zostać odrzucony z powodem przy przepisie na wejście

#### Scenario: Automatyzacja nie istnieje

- **WHEN** reguła wskazuje nazwę automatyzacji, której nie ma
- **THEN** zapis MUST zostać odrzucony z powodem przy polu automatyzacji

### Requirement: Koniec biegu nie uruchamia biegu

Reguła, której źródłem jest zdarzenie zakończenia biegu automatyzacji, MUST NOT nieść automatyzacji do uruchomienia.
Zapis takiej reguły MUST zostać odrzucony z powodem nazywającym pętlę.

#### Scenario: Reguła na koniec biegu z automatyzacją

- **WHEN** operator zapisuje regułę ze źródłem `automations.run.finished` i automatyzacją do uruchomienia
- **THEN** zapis MUST zostać odrzucony

#### Scenario: Reguła na koniec biegu, która tylko mówi

- **WHEN** operator zapisuje regułę ze źródłem `automations.run.finished` i powiadomieniem push
- **THEN** reguła MUST zostać zapisana
