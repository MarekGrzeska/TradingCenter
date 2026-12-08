## ADDED Requirements

### Requirement: Uruchomienie automatyzacji jest osobnym stanem odpalenia

Odpalenie reguły, która niesie automatyzację, MUST zgłosić pakietowi automatyzacji uruchomienie z wejściem wypełnionym
z atrybutów odpalenia i z kluczem tego odpalenia. Odpalenie MUST zapisać stan uruchomienia osobno od stanu Telegrama i
push: uruchomiono (z identyfikatorem biegu), odmówiono (z powodem) albo nie dotyczy. Żaden z trzech stanów MUST NOT
wstrzymywać pozostałych. Jedno odpalenie MUST dać najwyżej jeden bieg, także gdy zgłoszenie jest ponawiane.

#### Scenario: Reguła mówi i uruchamia

- **WHEN** odpala reguła z adresatem Telegrama i automatyzacją, a brama Telegrama nie odpowiada
- **THEN** bieg MUST zostać zgłoszony, a stan uruchomienia MUST być „uruchomiono” niezależnie od ponawianej wysyłki

#### Scenario: Ponowione zgłoszenie

- **WHEN** zgłoszenie uruchomienia nie dostało odpowiedzi i jest ponawiane dla tego samego odpalenia
- **THEN** MUST istnieć jeden bieg tego odpalenia

#### Scenario: Pakiet automatyzacji odmawia

- **WHEN** pakiet automatyzacji odpowiada odmową z powodu sufitu dziennego albo wyłączonej automatyzacji
- **THEN** stan uruchomienia MUST być „odmówiono” z tym powodem, a zgłoszenie MUST NOT być ponawiane

### Requirement: Uruchomienia podlegają rytmowi reguły

Uruchomienie automatyzacji MUST podlegać temu samemu czasowi martwemu i temu samemu sufitowi na godzinę co
powiadomienia reguły: przejście w czasie martwym MUST być wierszem historii bez uruchomienia, a odpalenie ponad sufit
MUST NOT zgłaszać biegu. Reguła jednorazowa, która tylko uruchamia, MUST wyłączyć się po przyjęciu pierwszego
zgłoszenia.

#### Scenario: Drugie zdarzenie w czasie martwym

- **WHEN** reguła z czasem martwym 30 minut dostaje drugie pasujące zdarzenie po 5 minutach
- **THEN** bieg MUST NOT zostać zgłoszony, a historia MUST nieść wiersz tego przejścia

#### Scenario: Reguła jednorazowa uruchamiająca

- **WHEN** reguła jednorazowa bez adresata uruchamia automatyzację i zgłoszenie zostaje przyjęte
- **THEN** reguła MUST zostać wyłączona
