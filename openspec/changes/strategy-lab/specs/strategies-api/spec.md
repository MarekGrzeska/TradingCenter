## ADDED Requirements

### Requirement: Kontrakt nazywa automatyzację jako autora i zlecającego

Autor rewizji i zlecający uruchomienie MUST przyjmować w kontrakcie trzy wartości: `operator`, `agent` i `automation`.
Pozycja `GET /runs` zlecona przez bieg automatyzacji MUST nieść zlecającego `automation` i numer tego biegu. Trasy REST
MUST NOT pozwalać wołającemu podać się za automatyzację: zapis rewizji i zlecenie uruchomienia przez REST MUST dalej
zapisywać operatora.

#### Scenario: Uruchomienie z biegu na liście

- **WHEN** wołający czyta `GET /runs` strategii, której uruchomienie zlecił bieg 57
- **THEN** pozycja MUST nieść zlecającego `automation` i numer biegu 57

#### Scenario: Terminal zleca uruchomienie strategii laboratorium

- **WHEN** operator zleca z terminala uruchomienie strategii założonej przez automatyzację
- **THEN** uruchomienie MUST mieć zlecającego `operator`
