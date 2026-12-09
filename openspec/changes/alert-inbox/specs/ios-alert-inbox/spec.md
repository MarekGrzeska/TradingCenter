## Purpose

Alerty w aplikacji iOS: segment „Alerty” w Archiwach z listą wszystkiego, o czym system powiadomił operatora, widok jednego
alertu z pełną treścią i otwieranie go z pushu i z alarmu.

## ADDED Requirements

### Requirement: Segment Alerty w Archiwach

Zakładka Archiwa MUST mieć segment „Alerty” obok Polymarketu, Newsów, Sociali i Artefaktów, widoczny tylko dla roli
`admin`. Segment MUST pokazywać odpalenia od najnowszego — nazwę reguły, godzinę (z dniem, gdy nie dzisiejsza) i początek
treści — i MUST dociągać starsze przy przewinięciu do końca listy. Segment MUST być tylko do odczytu: nie ma w nim akcji,
która zmienia regułę, wysyła wiadomość albo usuwa odpalenie.

#### Scenario: Lista po otwarciu

- **WHEN** operator otwiera Archiwa → Alerty
- **THEN** widzi najnowsze odpalenia wszystkich reguł, także te, które poszły tylko na Telegram

#### Scenario: Widz

- **WHEN** aplikację otwiera osoba z rolą `viewer`
- **THEN** segmentu „Alerty” w Archiwach nie ma

### Requirement: Widok alertu

Dotknięcie pozycji MUST otwierać alert: pełną treść, nazwę reguły, chwilę odpalenia i skutek w każdym kanale (Telegram,
push, automatyzacja). Gdy alert wskazuje miejsce, widok MUST mieć przycisk, który je otwiera (wykres instrumentu albo
artefakt). Treść MUST być tekstem do zaznaczenia, nie obrazem.

#### Scenario: Przejście na wykres

- **WHEN** operator w widoku alertu o US100 dotyka przycisku wykresu
- **THEN** aplikacja otwiera wykres US100 na interwale reguły

### Requirement: Push i alarm otwierają alert

Dotknięcie pushu odpalenia oraz „Otwórz” na alarmie MUST otwierać Archiwa → Alerty na widoku tego odpalenia. Link pushu z
wersji sprzed zmiany (wykres, artefakt, Sygnały) MUST nadal otwierać to, co otwierał.

#### Scenario: Push streszczenia filmu

- **WHEN** operator dotyka pushu reguły o nowym filmie
- **THEN** aplikacja otwiera ten alert z całym streszczeniem

#### Scenario: Stary link

- **WHEN** przychodzi push z linkiem do wykresu, wysłany przed wdrożeniem
- **THEN** aplikacja otwiera wykres jak dotąd
