## ADDED Requirements

### Requirement: Lista strategii niesie etykiety, pochodzenie i wynik ostatniego uruchomienia

Każda pozycja `GET /strategies` MUST nieść grupę, stan, tagi, pochodzenie, datę założenia oraz główne liczby najnowszego
zakończonego uruchomienia strategii (liczbę transakcji, zwrot całkowity, zwrot roczny, Sharpe'a i czas zakończenia) albo
ich brak, gdy żadne uruchomienie się nie zakończyło. Liczby MUST być tymi samymi co w pozycji tego uruchomienia w
`GET /runs`. Lista MUST dać się zawęzić po grupie, stanie, tagu, pochodzeniu, instrumencie i tekście z nazwy; kilka
filtrów naraz MUST zawężać łącznie. Lista bez filtrów MUST oddawać to samo co dotąd, uzupełnione o nowe pola.

#### Scenario: Strategia bez uruchomień

- **WHEN** wołający czyta listę, na której jest strategia bez zakończonego uruchomienia
- **THEN** jej pozycja MUST nieść etykiety i pochodzenie, a wynik ostatniego uruchomienia MUST być pusty

#### Scenario: Dwa filtry

- **WHEN** wołający czyta listę z grupą `FOMC` i stanem `candidate`
- **THEN** odpowiedź MUST zawierać wyłącznie strategie, które mają jedno i drugie

#### Scenario: Uruchomienie usunięte

- **WHEN** operator usuwa najnowsze zakończone uruchomienie strategii, która ma starsze
- **THEN** pozycja strategii MUST nieść liczby tego starszego

### Requirement: Etykiety ustawia jedna trasa, dla jednej albo wielu strategii

`POST /strategies/labels` MUST przyjmować od 1 do 100 identyfikatorów strategii oraz dowolne z pól: grupę (także pustą,
która grupę zdejmuje), stan, tagi do dodania i tagi do zdjęcia. Zapis MUST być wykonany dla wszystkich wskazanych
strategii albo dla żadnej. Odmowa MUST nazywać strategię i powód. Odpowiedź MUST nieść etykiety każdej zmienionej
strategii. Trasa MUST podlegać tym samym regułom dostępu co pozostałe trasy pakietu.

#### Scenario: Tag dla dwudziestu strategii

- **WHEN** wołający dodaje tag `momentum` dwudziestu strategiom, z których każda ma własne tagi
- **THEN** każda MUST mieć swoje dotychczasowe tagi i `momentum`

#### Scenario: Jedna ze strategii nie istnieje

- **WHEN** wśród pięciu wskazanych identyfikatorów jeden nie odpowiada żadnej strategii
- **THEN** zapis MUST zostać odrzucony z tym identyfikatorem, a etykiety pozostałych czterech MUST pozostać bez zmian

#### Scenario: Oglądający

- **WHEN** osoba z rolą `viewer` wysyła `POST /strategies/labels`
- **THEN** odpowiedź MUST być odmową
