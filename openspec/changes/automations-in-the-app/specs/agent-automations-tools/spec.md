## Purpose

Narzędzia, którymi agent w rozmowie operatora szuka i czyta artefakty, czyta automatyzacje i ich biegi, zakłada,
zmienia, usuwa i uruchamia automatyzacje — i jak pokazuje operatorowi artefakt, o którym mówi.

## ADDED Requirements

### Requirement: Rozmowa szuka i czyta artefakty

Gdy pakiet automatyzacji jest zamontowany, rozmowa MUST mieć narzędzie listy artefaktów z wyszukiwaniem w tytule i
streszczeniu, z filtrem kolekcji i automatyzacji oraz z kolejnością od najnowszego albo od najstarszego. Lista MUST
nieść opisy bez treści. Rozmowa MUST mieć też narzędzie odczytu jednego artefaktu, które zwraca opis i słowa treści:
bez znaczników, stylów i rysunków, porcjami o ograniczonej liczbie znaków, z miejscem, od którego czytać dalej. Gdy
pakiet nie jest zamontowany, rozmowa MUST NOT mieć tych narzędzi.

#### Scenario: Pytanie o wczorajszą analizę

- **WHEN** operator pyta w rozmowie, co mówiła ostatnia analiza PSV
- **THEN** agent MUST móc znaleźć najnowszy artefakt kolekcji `psv-us100` i przeczytać jego treść

#### Scenario: Szukanie po słowie

- **WHEN** agent szuka artefaktów ze słowem „FOMC”
- **THEN** lista MUST nieść te artefakty, których tytuł albo streszczenie zawiera to słowo bez względu na wielkość liter

#### Scenario: Duża strona

- **WHEN** agent czyta artefakt HTML w stylu domu, który ma 80 KB
- **THEN** narzędzie MUST zwrócić tylko słowa strony, w porcji nie większej niż limit, i MUST podać, skąd czytać dalej

### Requirement: Rozmowa zakłada, zmienia, usuwa i uruchamia automatyzacje

Rozmowa MUST mieć narzędzia: listy skilli, odczytu skilla, listy automatyzacji, zbioru narzędzi dozwolonych w biegach,
założenia, zmiany i usunięcia automatyzacji, uruchomienia automatyzacji oraz listy i szczegółów biegów. Zapisy z
rozmowy MUST być przyjmowane bez osobnego potwierdzenia i MUST podlegać tym samym odmowom co zapis z terminala: profil
narzędzi tylko z zamkniętego zbioru, istniejący skill, poprawny harmonogram. Założenie MUST odmówić nazwy, która już
istnieje. Zmiana i usunięcie MUST wskazywać wersję automatyzacji, którą agent przeczytał, i MUST zostać odrzucone, gdy
automatyzacja zmieniła się od tego odczytu, żeby agent nigdy nie nadpisał ani nie usunął wersji, której nie widział.
Uruchomienie z rozmowy MUST mieć źródło `operator` i MUST liczyć się do dziennego sufitu biegów.

#### Scenario: Agent zakłada automatyzację na prośbę operatora

- **WHEN** operator prosi w rozmowie o codzienny przegląd o 07:30 i agent zapisuje automatyzację ze skillem, profilem i
  harmonogramem
- **THEN** automatyzacja MUST powstać, a terminal i aplikacja iOS MUST ją pokazywać

#### Scenario: Nazwa już zajęta

- **WHEN** agent zakłada automatyzację o nazwie, która już istnieje
- **THEN** założenie MUST zostać odrzucone, a istniejąca automatyzacja MUST pozostać bez zmian

#### Scenario: Zmiana nieaktualnej wersji

- **WHEN** operator zmienił automatyzację w terminalu, a agent wysyła zmianę albo usunięcie z wersją przeczytaną
  wcześniej
- **THEN** wywołanie MUST zostać odrzucone z prośbą o ponowny odczyt, a automatyzacja MUST pozostać taka, jak ją
  zostawił operator

#### Scenario: Profil z narzędziem spoza zbioru

- **WHEN** agent zapisuje automatyzację z narzędziem składania zleceń w profilu
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym to narzędzie

### Requirement: Rozmowa nie usuwa artefaktów, skilli ani biegów i nie pisze skilli

Narzędzia rozmowy MUST NOT obejmować usunięcia skilla, biegu ani artefaktu, zapisu skilla, zapisu artefaktu ani
odbioru i zakończenia biegu. Narzędzia automatyzacji MUST NOT być oferowane zespołom.

#### Scenario: Lista narzędzi rozmowy

- **WHEN** przegląda się narzędzia, które rozmowa dostaje od pakietu automatyzacji
- **THEN** jedynym narzędziem usuwającym MUST być usunięcie automatyzacji i MUST NOT być wśród nich zapisu skilla ani
  narzędzia runnera

#### Scenario: Zespół

- **WHEN** zespół dostaje swoje narzędzia
- **THEN** MUST NOT być wśród nich żadnego narzędzia pakietu automatyzacji

### Requirement: Agent pokazuje artefakt linkiem

Gdy agent w odpowiedzi wskazuje konkretny artefakt, MUST podać link `tradingcenter://artifacts/<id>` obok tytułu.
Identyfikator MUST pochodzić z narzędzia, które w tej rozmowie zwróciło ten artefakt.

#### Scenario: Odpowiedź o analizie

- **WHEN** agent streszcza artefakt, który przeczytał
- **THEN** odpowiedź MUST nieść jego tytuł i link `tradingcenter://artifacts/<id>` z jego identyfikatorem
