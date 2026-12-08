## ADDED Requirements

### Requirement: News zachowuje autora, gdy feed go podaje

Pakiet MUST zapisywać autora newsa, gdy pozycja feedu go niesie, dokładnie tak, jak feed go podaje. Brak autora w
feedzie MUST być zapisany jako brak, nigdy jako wydawca ani pusty napis. Odczyt newsów MUST nieść autora.

#### Scenario: Pozycja z autorem

- **WHEN** pozycja feedu niesie pole autora
- **THEN** zapisany news MUST nieść tę wartość bez zmian

#### Scenario: Pozycja bez autora

- **WHEN** pozycja feedu nie podaje autora
- **THEN** autor zapisanego newsa MUST być pusty
