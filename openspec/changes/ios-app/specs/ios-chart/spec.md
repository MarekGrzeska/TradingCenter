## Purpose

Wykres instrumentu na telefonie: świece z archiwum na żywo, wskaźniki i rysunki agenta, z tymi samymi kształtami
co w terminalu, w układzie pionowym i poziomym, odporny na przejścia aplikacji w tło.

## ADDED Requirements

### Requirement: Jeden wykres, świece z archiwum na żywo

Zakładka Rynek MUST pokazywać jeden wykres wybranego instrumentu i interwału, przy czym interwał MUST być spośród
zbieranych dla tego instrumentu. Świece MUST pochodzić z subskrypcji archiwum, która zaczyna się od snapshotu.
Każde połączenie, także ponowione, MUST użyć nowego jednorazowego biletu. Przewinięcie w lewo MUST dociągać starsze
świece z odczytu zakresu.

#### Scenario: Zmiana interwału

- **WHEN** operator przełącza US100 z M5 na H1
- **THEN** wykres pokazuje snapshot H1, a świece M5 nie mieszają się z nim

#### Scenario: Ponowienie po zerwaniu

- **WHEN** gniazdo świec zostaje zerwane
- **THEN** aplikacja prosi o nowy bilet przed ponownym połączeniem i nie używa drugi raz zużytego

### Requirement: Powrót z tła zaczyna od nowego snapshotu

Przy przejściu w tło aplikacja MUST zamknąć subskrypcję świec. Po powrocie na pierwszy plan MUST otworzyć nową, a jej
snapshot MUST zastąpić świece pokazane wcześniej. Wykres MUST NOT pokazywać świec sprzed tła jako bieżących.

#### Scenario: Telefon w kieszeni przez godzinę

- **WHEN** aplikacja wraca na pierwszy plan po godzinie
- **THEN** ostatnia świeca na wykresie pochodzi z nowego snapshotu, bez luki po godzinie w tle

### Requirement: Warstwa rysująca nie łączy się z siecią

Część rysująca wykres MUST NOT wykonywać żądań sieciowych ani przechowywać tokenów. Świece, wskaźniki, rysunki
i motyw MUST dostawać od natywnej części aplikacji, a odsyłać MUST tylko dotknięcia, widoczny zakres i prośbę
o starsze świece.

#### Scenario: Strona wykresu próbuje sięgnąć do sieci

- **WHEN** test ładuje stronę wykresu z polityką bezpieczeństwa treści aplikacji
- **THEN** każde żądanie sieciowe ze strony jest zablokowane, a wykres rysuje się z danych podanych przez powłokę

### Requirement: Rysunki agenta te same co w terminalu

Wykres MUST pokazywać rysunki agenta przypisane do instrumentu (strefa, linia trendu, promień, profil czasu,
znacznik) w tym samym kształcie co terminal. Dotknięcie rysunku MUST otworzyć arkusz z jego polami cen i etykietą.
Zapis i usunięcie z arkusza MUST iść przez ten sam kontrakt rysunków co w terminalu, więc zmiana MUST być widoczna
w terminalu przy jego następnym odczycie.

#### Scenario: Przesunięcie strefy z telefonu

- **WHEN** operator zmienia w arkuszu górną krawędź strefy i zapisuje
- **THEN** strefa na telefonie się przesuwa, a terminal pokazuje nową krawędź przy następnym odczycie rysunków

### Requirement: Wskaźniki z serwera, zapamiętane per instrument

Wskaźniki MUST być wybierane z katalogu archiwum i liczone przez archiwum. Aplikacja MUST NOT liczyć ich sama.
Wybór wskaźników MUST być zapamiętany na urządzeniu dla każdego instrumentu.

#### Scenario: EMA po ponownym uruchomieniu

- **WHEN** operator dodał EMA 50 do US100 i uruchamia aplikację ponownie
- **THEN** wykres US100 pokazuje EMA 50 policzoną przez archiwum

### Requirement: Własny numer zastosowanych poleceń wykresu

Aplikacja MUST stosować polecenia wykresu agenta nowsze niż numer, który sama zapisała na urządzeniu, i MUST NOT
dzielić tego numeru z terminalem. Polecenie wydane z telefonu i polecenie wydane z terminalu MUST być stosowane przez
każdego konsumenta, który go jeszcze nie zastosował.

#### Scenario: Polecenie z terminalu, telefon wyłączony

- **WHEN** agent w terminalu ustawia DE40 H1, a aplikacja była zamknięta
- **THEN** po otwarciu aplikacja ustawia DE40 H1 raz i zapisuje jego numer

### Requirement: Wykres poziomo

Obrót telefonu do poziomu na zakładce Rynek MUST pokazać wykres na pełnym ekranie z interwałem, ceną i wskaźnikami,
bez paska zakładek. Długie przytrzymanie MUST pokazać celownik i odczyt OHLC świecy.

#### Scenario: Obrót w trakcie strumienia

- **WHEN** operator obraca telefon, gdy przychodzą świece
- **THEN** wykres zmienia układ bez nowego snapshotu i bez utraty świec
