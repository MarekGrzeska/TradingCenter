## ADDED Requirements

### Requirement: Automatyzacja składa się ze skilla, wejścia, wyzwalacza, profilu narzędzi i granic

Automatyzacja MUST nieść: nazwę nadaną przez operatora, nazwę skilla, schemat i wartości domyślne wejścia, listę
narzędzi, limit czasu biegu, najdłuższe dopuszczalne opóźnienie startu oraz stan włączona albo wyłączona.
Automatyzacja MAY nieść harmonogram. Automatyzacja MUST NOT nieść treści skilla ani numeru rewizji: bieg bierze
najnowszą rewizję w chwili odbioru.

#### Scenario: Zapis automatyzacji

- **WHEN** operator zapisuje automatyzację wskazującą istniejący skill, z listą narzędzi i limitem 20 minut
- **THEN** automatyzacja MUST zostać zapisana jako włączona i MUST pojawić się na liście

#### Scenario: Skill nie istnieje

- **WHEN** zapis wskazuje nazwę skilla, którego nie ma w magazynie
- **THEN** zapis MUST zostać odrzucony z powodem przy polu skilla

### Requirement: Profil narzędzi jest wybierany z zamkniętego zbioru

Lista narzędzi automatyzacji MUST zawierać wyłącznie narzędzia ze zbioru dozwolonego w biegach. Zbiór MUST NOT
zawierać narzędzi zapisu na rachunku demo ani realnym, wysyłki Telegram, tworzenia, zmiany ani uruchamiania zespołów,
zapisu reguł alertów, zapisu skilli ani automatyzacji, ani powłoki. Zapis z narzędziem spoza zbioru MUST zostać
odrzucony z nazwą tego narzędzia. Katalog MUST udostępniać ten zbiór do odczytu.

#### Scenario: Narzędzie zapisu na rachunku w profilu

- **WHEN** operator zapisuje automatyzację z `place_order` na liście narzędzi
- **THEN** zapis MUST zostać odrzucony z nazwą tego narzędzia

#### Scenario: Profil z odczytów i rysunków

- **WHEN** lista zawiera odczyt świec, rysowanie na wykresie, zapis artefaktu i pobieranie stron
- **THEN** zapis MUST zostać przyjęty

### Requirement: Automatyzację można uruchomić ręcznie, z harmonogramu albo regułą alertu

Włączona automatyzacja MUST dać się uruchomić przez operatora z podanym wejściem. Automatyzacja z harmonogramem MUST
być uruchamiana o jego porach. Automatyzacja MUST przyjmować uruchomienie zgłoszone przez pakiet alertów w imieniu
reguły. Wyłączona automatyzacja MUST odmawiać każdego uruchomienia z powodem. Wejście MUST być sprawdzane wobec
schematu automatyzacji przed utworzeniem biegu.

#### Scenario: Ręczne uruchomienie z wejściem

- **WHEN** operator uruchamia automatyzację z adresem artykułu jako wejściem
- **THEN** MUST powstać bieg w kolejce z tym wejściem i źródłem `operator`

#### Scenario: Wejście niezgodne ze schematem

- **WHEN** uruchomienie nie niesie pola, którego schemat wejścia wymaga
- **THEN** bieg MUST NOT powstać, a odmowa MUST nazwać pole

#### Scenario: Automatyzacja wyłączona

- **WHEN** reguła alertu zgłasza uruchomienie wyłączonej automatyzacji
- **THEN** bieg MUST NOT powstać, a odpowiedź MUST nieść powód „wyłączona”

### Requirement: Harmonogram to pory dnia w czasie operatora, każda najwyżej raz

Harmonogram MUST być listą pór `HH:MM` i dni tygodnia w strefie Europe/Warsaw. Każda pora danego dnia MUST dać
najwyżej jeden bieg. Pora, która minęła, gdy proces nie działał, MUST zostać odrobiona, jeśli od niej minęło nie
więcej niż 60 minut, a w przeciwnym razie pominięta i zapisana jako pominięta.

#### Scenario: Pora nadeszła

- **WHEN** nadchodzi 06:30 w dniu z harmonogramu włączonej automatyzacji
- **THEN** MUST powstać jeden bieg ze źródłem `schedule`

#### Scenario: Dwa tyknięcia zegara w tej samej minucie

- **WHEN** zegar pakietu sprawdza harmonogram dwa razy dla tej samej pory
- **THEN** MUST istnieć jeden bieg tej pory

#### Scenario: Proces wstał po trzech godzinach

- **WHEN** proces startuje o 09:40, a pora 06:30 nie dała biegu
- **THEN** bieg MUST NOT powstać, a pora MUST być widoczna jako pominięta
