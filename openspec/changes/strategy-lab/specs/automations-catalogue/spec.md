## ADDED Requirements

### Requirement: Automatyzacja niesie limit tur biegu

Automatyzacja MUST nieść limit tur biegu: liczbę od 1 do 400, domyślnie 80. Zapis z wartością spoza zakresu MUST zostać
odrzucony z powodem przy tym polu. Odbiór biegu MUST nieść limit tur automatyzacji z chwili odbioru. Automatyzacja
zapisana przed tą zmianą MUST mieć limit 80.

#### Scenario: Automatyzacja bez podanego limitu

- **WHEN** operator zapisuje automatyzację bez limitu tur
- **THEN** automatyzacja MUST mieć limit 80, a odbiór jej biegu MUST nieść 80

#### Scenario: Limit ponad sufit

- **WHEN** zapis podaje limit tur 1000
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym pole i zakres

### Requirement: Narzędzia pytań i narzędzia badawcze strategii należą do zbioru biegu

Zbiór narzędzi dozwolonych w biegach MUST zawierać `leave_questions` i `read_operator_input` oraz narzędzia badawcze
strategii: `automation_save_strategy`, `automation_run_backtest` i `automation_label_strategy`. Zbiór MUST NOT zawierać
narzędzi strategii przeznaczonych dla rozmowy, które zapisują rewizję albo szkic, uruchamiają albo usuwają backtest lub
ustawiają etykiety. Profil, który wymienia którekolwiek narzędzie badawcze strategii, MUST NOT wymieniać narzędzi
pobierania stron ani przeszukiwania internetu; zapis takiego profilu MUST zostać odrzucony z nazwami kolidujących
narzędzi.

#### Scenario: Profil biegu backtestów

- **WHEN** operator zapisuje automatyzację z odczytem strategii, trzema narzędziami badawczymi, narzędziami pytań i
  zapisem artefaktu
- **THEN** zapis MUST zostać przyjęty

#### Scenario: Narzędzie badawcze razem z siecią

- **WHEN** profil wymienia `automation_save_strategy` i pobieranie stron
- **THEN** zapis MUST zostać odrzucony z nazwami obu narzędzi

#### Scenario: Narzędzie rozmowy w profilu

- **WHEN** profil wymienia `save_strategy`
- **THEN** zapis MUST zostać odrzucony z nazwą tego narzędzia
