## Purpose

Segment automatyzacji w aplikacji iOS: co istnieje, co się ostatnio wydarzyło, i dwie czynności za Face ID —
uruchomienie i anulowanie biegu — bez edycji automatyzacji i skilli.

## ADDED Requirements

### Requirement: Lista automatyzacji z ostatnim biegiem

Zakładka „Automatyka” (dawniej „Sygnały”) MUST mieć segment „Automatyzacje” z listą automatyzacji: nazwa, skill, czy jest włączona, pory
harmonogramu oraz stan, czas i powód ostatniego biegu. Lista MUST dać się odświeżyć pociągnięciem. Gdy pakiet
automatyzacji nie jest zamontowany, segment MUST to powiedzieć zamiast pokazywać pustą listę.

#### Scenario: Poranny bieg się nie udał

- **WHEN** ostatni bieg automatyzacji zakończył się stanem `failed`
- **THEN** wiersz tej automatyzacji MUST pokazać stan `failed` i powód

### Requirement: Szczegóły automatyzacji to jej biegi i ich artefakty

Dotknięcie automatyzacji MUST otworzyć jej opis, pola wejścia i listę biegów od najnowszego: stan, źródło (ręcznie,
harmonogram, reguła alertu), czasy, powód zakończenia i streszczenie. Bieg, który zapisał artefakty, MUST je wymieniać,
a dotknięcie artefaktu MUST otwierać jego podgląd.

#### Scenario: Z biegu do analizy

- **WHEN** operator dotyka artefaktu na liście biegów
- **THEN** aplikacja MUST otworzyć podgląd tego artefaktu

### Requirement: Uruchomienie i anulowanie za Face ID

Szczegóły MUST pozwalać uruchomić automatyzację z formularzem jej pól wejścia; pole wymagane bez wartości domyślnej
MUST blokować wysłanie. Bieg w stanie `queued` MUST dać się anulować. Obie czynności MUST wymagać potwierdzenia
biometrią urządzenia tuż przed wysłaniem; odmowa biometrii MUST NOT wysyłać niczego. Odmowa pakietu (np. dzienny sufit)
MUST być pokazana z powodem. Aplikacja MUST NOT oferować tworzenia, zmiany ani usuwania automatyzacji i skilli.

#### Scenario: Ręczna analiza artykułu

- **WHEN** operator wpisuje adres artykułu w polu `url`, potwierdza Face ID i wysyła
- **THEN** bieg MUST powstać ze źródłem `operator` i pojawić się na liście biegów jako `queued`

#### Scenario: Face ID odrzucone

- **WHEN** biometria nie potwierdza operatora
- **THEN** żadne żądanie MUST NOT zostać wysłane

#### Scenario: Sufit dzienny

- **WHEN** pakiet odrzuca uruchomienie, bo dzienny sufit biegów jest osiągnięty
- **THEN** aplikacja MUST pokazać ten powód, a lista biegów MUST pozostać bez zmian
