## ADDED Requirements

### Requirement: Lista strategii jest grupowana według wyboru operatora

Zakładka Strategies MUST pozwalać wybrać, według czego lista jest dzielona na sekcje: grupy, stanu, instrumentu,
interwału, pochodzenia albo tagu, oraz pokazać ją bez podziału. Każda sekcja MUST mieć nazwę i liczbę strategii i MUST
dać się zwinąć. Strategia bez grupy albo bez tagów MUST stać w sekcji, która to mówi. Przy podziale według tagu
strategia z kilkoma tagami MUST stać w sekcji każdego z nich. Stany i pochodzenie MUST być pokazywane po polsku. Wybór
podziału, zwinięte sekcje, sortowanie i filtry MUST być pamiętane między wizytami w tej samej przeglądarce.

#### Scenario: Podział według grupy

- **WHEN** operator wybiera podział według grupy, a lista ma strategie w grupach `FOMC` i `Laboratorium` oraz dwie bez grupy
- **THEN** zakładka MUST pokazać trzy sekcje, każdą z liczbą strategii, w tym jedną dla strategii bez grupy

#### Scenario: Podział według tagu

- **WHEN** operator wybiera podział według tagu, a strategia ma tagi `momentum` i `kalendarz`
- **THEN** strategia MUST być widoczna w obu sekcjach

#### Scenario: Powrót do zakładki

- **WHEN** operator wybrał podział według stanu, zwinął sekcję odrzuconych i wraca do zakładki po przeładowaniu strony
- **THEN** lista MUST być podzielona według stanu, a sekcja odrzuconych MUST być zwinięta

### Requirement: Strategie i sekcje dają się sortować

Zakładka MUST pozwalać sortować strategie wewnątrz sekcji według daty założenia, daty ostatniej zmiany, nazwy, liczby
prób i zwrotu rocznego ostatniego zakończonego uruchomienia, rosnąco albo malejąco. Strategia bez zakończonego
uruchomienia MUST stać na końcu przy sortowaniu według wyniku, w obu kierunkach. Zakładka MUST pozwalać ustawić
kolejność sekcji: według nazwy, liczby strategii albo najnowszej zmiany w sekcji; sekcja strategii bez wartości MUST
stać ostatnia. Sortowanie jest funkcją listy: jej wynik MUST być ten sam przy tych samych danych.

#### Scenario: Najnowsze na górze

- **WHEN** operator sortuje według daty założenia malejąco przy podziale według grupy
- **THEN** w każdej sekcji strategia założona najpóźniej MUST stać pierwsza

#### Scenario: Sortowanie według wyniku

- **WHEN** sekcja ma strategie ze zwrotem rocznym 12% i 4% oraz strategię bez uruchomień, a operator sortuje według wyniku malejąco
- **THEN** kolejność MUST być: 12%, 4%, strategia bez uruchomień

### Requirement: Lista strategii jest filtrowana po etykietach

Zakładka MUST pozwalać zawęzić listę po stanie, tagu, pochodzeniu, grupie, instrumencie, interwale i tekście z nazwy,
łącznie. Strategie w stanie `rejected` MUST być domyślnie ukryte, a zakładka MUST mówić, ile ich ukrywa, i pozwalać je
pokazać. Gdy filtry nie zostawiają żadnej strategii, zakładka MUST nazwać czynne filtry zamiast pokazywać pustą listę.
Liczniki sekcji MUST liczyć strategie po zastosowaniu filtrów.

#### Scenario: Odrzucone ukryte

- **WHEN** operator otwiera zakładkę, a czterdzieści strategii ma stan `rejected`
- **THEN** lista MUST ich nie pokazywać i MUST mówić, że czterdzieści odrzuconych jest ukrytych

#### Scenario: Filtr bez wyników

- **WHEN** operator filtruje po tagu `wybicie` i instrumencie GOLD, a żadna strategia nie ma jednego i drugiego
- **THEN** zakładka MUST powiedzieć, że nic nie pasuje, i nazwać oba filtry

### Requirement: Operator ustawia etykiety jednej strategii i wielu zaznaczonych

Przy otwartej strategii zakładka MUST pokazywać jej grupę, stan, tagi i pochodzenie i MUST pozwalać grupę, stan i tagi
zmienić; pole grupy MUST podpowiadać grupy będące w użyciu. Lista MUST pozwalać zaznaczyć wiele strategii i jednym
działaniem ustawić im grupę albo stan, dodać tag albo go zdjąć. Karta strategii na liście MUST pokazywać stan i tagi, a
przy pochodzeniu `automation` nazwę automatyzacji. Odmowa pakietu MUST być pokazana z powodem, a lista MUST pozostać w
stanie sprzed próby. Zmiana etykiet MUST NOT oznaczać edytora jako zmienionego ani tworzyć rewizji.

#### Scenario: Grupa dla zaznaczonych

- **WHEN** operator zaznacza sześć strategii i ustawia im grupę `Koniec dnia`
- **THEN** wszystkie sześć MUST przejść do sekcji `Koniec dnia` bez przeładowania strony

#### Scenario: Podpowiedź grupy

- **WHEN** operator wpisuje `fo` w polu grupy, a istnieje grupa `FOMC`
- **THEN** pole MUST podpowiedzieć `FOMC`

#### Scenario: Odmowa pakietu

- **WHEN** pakiet odrzuca zapis, bo jedna z zaznaczonych strategii miałaby trzynaście tagów
- **THEN** zakładka MUST pokazać powód z nazwą tej strategii, a etykiety na liście MUST pozostać bez zmian

### Requirement: Backtests przyjmuje filtry etykiet

Lista uruchomień wszystkich strategii w zakładce Backtests MUST dać się zawęzić po grupie, stanie i tagu strategii, do
której uruchomienie należy, łącznie z filtrami, które zakładka już ma.

#### Scenario: Uruchomienia jednej grupy

- **WHEN** operator otwiera Backtests bez wybranej strategii i wybiera grupę `FOMC`
- **THEN** lista MUST pokazywać wyłącznie uruchomienia strategii z grupy `FOMC`
