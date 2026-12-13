## MODIFIED Requirements

### Requirement: Tożsamość rozstrzyga, po którą powierzchnię wolno sięgnąć

Sama obecność tożsamości MUST NOT wystarczać do sięgnięcia po dowolną trasę. Archiwum MUST
trzymać zapis tego, która tożsamość ma prawo do której powierzchni, i MUST odmówić
żądaniu spoza tego zapisu — nawet gdy żądanie niesie tożsamość, którą platforma
uwierzytelniła.

Wymaganie to istnieje, bo brama platformy autoryzuje **aplikację**, nie trasę: wpuszczenie
wołającego, który potrzebuje wyłącznie narzędzi, otwiera mu bez tego zapisu również trasy
zmieniające stan archiwum — rozpoczęcie zbierania pary i skasowanie jej danych.

Zapis MUST rozróżniać co najmniej: wołających sięgających po powierzchnię narzędziową
i wołających sięgających po kontrakt REST. Wołający uprawniony do jednej z nich MUST NOT
być tym samym uprawniony do drugiej. Rozpoczęcie zbierania przez narzędzie (`market-data-tools`) nie otwiera
wołającemu narzędzi żadnej trasy REST; skasowanie pary pozostaje wyłącznie trasą REST.

Każda para „tożsamość — powierzchnia, do której nie ma prawa" MUST mieć test odmowy.
Zapis bez testu trybu awarii jest listą, o której nikt nie wie, czy działa.

#### Scenario: Wołający narzędzi sięga po zapis

- **WHEN** wołający uprawniony wyłącznie do powierzchni narzędziowej wysyła do trasy REST żądanie
  rozpoczynające zbieranie pary albo kasujące jej dane
- **THEN** archiwum MUST odmówić
- **AND** MUST NOT wykonać żądania

#### Scenario: Wołający REST sięga po narzędzia

- **WHEN** wołający uprawniony wyłącznie do kontraktu REST wysyła żądanie pod adres
  powierzchni narzędziowej
- **THEN** archiwum MUST odmówić

#### Scenario: Wołający uprawniony

- **WHEN** wołający wysyła żądanie do powierzchni, do której zapis daje mu prawo
- **THEN** żądanie przechodzi

#### Scenario: Tożsamość nieznana zapisowi

- **WHEN** żądanie niesie tożsamość, której zapis nie wymienia
- **THEN** archiwum MUST odmówić, zamiast potraktować ją jak uprawnioną
