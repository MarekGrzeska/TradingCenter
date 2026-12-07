## ADDED Requirements

### Requirement: Katalog mówi, czy push dotrze

Katalog źródeł MUST mówić, czy pakiet może wysyłać push (są wszystkie ustawienia APNs) i ile urządzeń jest
zarejestrowanych i aktywnych, tak by formularz w każdym ekranie mógł ostrzec przed regułą, która mówi tylko pushem,
a push nie dotrze.

#### Scenario: Push bez kluczy

- **WHEN** ekran czyta katalog w procesie bez ustawień APNs
- **THEN** katalog MUST mówić, że push jest wyłączony
