## Purpose

Narzędzia, którymi agent w rozmowie operatora szuka i czyta artefakty, czyta automatyzacje i ich biegi, zapisuje
automatyzacje i je uruchamia — i jak pokazuje operatorowi artefakt, o którym mówi.

## ADDED Requirements

### Requirement: Rozmowa szuka i czyta artefakty

Gdy pakiet automatyzacji jest zamontowany, rozmowa MUST mieć narzędzie listy artefaktów z wyszukiwaniem w tytule i
streszczeniu, z filtrem kolekcji i automatyzacji oraz z kolejnością od najnowszego albo od najstarszego. Lista MUST
nieść opisy bez treści. Rozmowa MUST mieć też narzędzie odczytu jednego artefaktu, które zwraca opis i treść. Gdy
pakiet nie jest zamontowany, rozmowa MUST NOT mieć tych narzędzi.

#### Scenario: Pytanie o wczorajszą analizę

- **WHEN** operator pyta w rozmowie, co mówiła ostatnia analiza PSV
- **THEN** agent MUST móc znaleźć najnowszy artefakt kolekcji `psv-us100` i przeczytać jego treść

#### Scenario: Szukanie po słowie

- **WHEN** agent szuka artefaktów ze słowem „FOMC”
- **THEN** lista MUST nieść te artefakty, których tytuł albo streszczenie zawiera to słowo bez względu na wielkość liter

### Requirement: Rozmowa zapisuje i uruchamia automatyzacje

Rozmowa MUST mieć narzędzia: listy skilli, odczytu skilla, listy automatyzacji, zbioru narzędzi dozwolonych w biegach,
zapisu automatyzacji, uruchomienia automatyzacji oraz listy i szczegółów biegów. Zapis automatyzacji z rozmowy MUST być
przyjmowany bez osobnego potwierdzenia i MUST podlegać tym samym odmowom co zapis z terminala: profil narzędzi tylko z
zamkniętego zbioru, istniejący skill, poprawny harmonogram. Uruchomienie z rozmowy MUST mieć źródło `operator` i MUST
liczyć się do dziennego sufitu biegów.

#### Scenario: Agent zakłada automatyzację na prośbę operatora

- **WHEN** operator prosi w rozmowie o codzienny przegląd o 07:30 i agent zapisuje automatyzację ze skillem, profilem i
  harmonogramem
- **THEN** automatyzacja MUST powstać, a terminal i aplikacja iOS MUST ją pokazywać

#### Scenario: Profil z narzędziem spoza zbioru

- **WHEN** agent zapisuje automatyzację z narzędziem składania zleceń w profilu
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym to narzędzie

### Requirement: Rozmowa nie usuwa i nie pisze skilli

Narzędzia rozmowy MUST NOT obejmować usunięcia skilla, automatyzacji, biegu ani artefaktu, zapisu skilla, zapisu
artefaktu ani odbioru i zakończenia biegu. Narzędzia automatyzacji MUST NOT być oferowane zespołom.

#### Scenario: Lista narzędzi rozmowy

- **WHEN** przegląda się narzędzia, które rozmowa dostaje od pakietu automatyzacji
- **THEN** MUST NOT być wśród nich narzędzia usuwającego ani zapisu skilla, ani narzędzia runnera

#### Scenario: Zespół

- **WHEN** zespół dostaje swoje narzędzia
- **THEN** MUST NOT być wśród nich żadnego narzędzia pakietu automatyzacji

### Requirement: Agent pokazuje artefakt linkiem

Gdy agent w odpowiedzi wskazuje konkretny artefakt, MUST podać link `tradingcenter://artifacts/<id>` obok tytułu.
Identyfikator MUST pochodzić z narzędzia, które w tej rozmowie zwróciło ten artefakt.

#### Scenario: Odpowiedź o analizie

- **WHEN** agent streszcza artefakt, który przeczytał
- **THEN** odpowiedź MUST nieść jego tytuł i link `tradingcenter://artifacts/<id>` z jego identyfikatorem
