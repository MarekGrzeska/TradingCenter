## Purpose

Archiwum alertów w pakiecie alertów: każde odpalenie każdej reguły, z pełną treścią i skutkiem w każdym kanale, czytane
listą wstecz i pojedynczo, i zachowane także wtedy, gdy reguły już nie ma.

## ADDED Requirements

### Requirement: Lista odpaleń wszystkich reguł

Kontrakt REST pakietu MUST udostępniać listę odpaleń wszystkich reguł, od najnowszego, stronicowaną kursorem po czasie
odpalenia, z co najwyżej 50 pozycjami na stronę. Każda pozycja MUST nieść identyfikator odpalenia, chwilę odpalenia, nazwę
reguły z chwili odpalenia, początek treści i stan doręczenia w każdym kanale, którym reguła mówiła. Lista MUST obejmować
odpalenia niezależnie od kanału — Telegram, push, automatyzacja albo ich połączenie — i MUST NOT pomijać odpalenia, którego
doręczenie się nie udało. Lista i odpalenie MUST być dostępne tylko dla roli `admin`, tak jak reguły.

#### Scenario: Przewijanie wstecz

- **WHEN** operator prosi o pierwszą stronę, a potem o następną kursorem z pierwszej
- **THEN** dostaje najpierw 50 najnowszych odpaleń, potem 50 wcześniejszych, bez powtórzeń i bez luk

#### Scenario: Alert tylko na Telegram

- **WHEN** odpala reguła bez pushu, z adresatem w Telegramie
- **THEN** odpalenie jest na liście ze stanem doręczenia Telegrama i bez stanu pushu

#### Scenario: Widz nie widzi alertów

- **WHEN** osoba z rolą `viewer` prosi o listę odpaleń
- **THEN** pakiet odmawia, tak jak przy regułach

### Requirement: Odpalenie w całości

Kontrakt MUST zwracać jedno odpalenie po identyfikatorze: pełną treść tak, jak została wysłana, chwilę odpalenia, nazwę
reguły, stan i powód w każdym kanale, identyfikator uruchomienia automatyzacji, jeśli była, oraz link miejsca, które alert
wskazuje (wykres, artefakt), jeśli takie ma. Nieznany identyfikator MUST dawać 404.

#### Scenario: Streszczenie filmu

- **WHEN** operator otwiera odpalenie reguły na zdarzeniu przeczytanego filmu
- **THEN** dostaje całe streszczenie, nie przycięte do długości pushu

### Requirement: Historia przeżywa usunięcie reguły

Usunięcie reguły MUST NOT usuwać jej odpaleń. Odpalenie MUST zachować nazwę reguły i link z chwili odpalenia i pozostać na
liście i pod swoim identyfikatorem. Narzędzia agenta i kontrakt MUST opisywać usunięcie reguły jako usunięcie reguły, nie
jej historii. Odpalenia zapisane przed tą zmianą MUST mieć nazwę reguły uzupełnioną z reguły, do której należą.

#### Scenario: Reguła usunięta po odpaleniu

- **WHEN** reguła odpala, a potem operator ją usuwa
- **THEN** jej odpalenie jest dalej na liście z nazwą reguły i pełną treścią

### Requirement: Push otwiera swoje odpalenie

Link pushu odpalenia MUST wskazywać to odpalenie w archiwum alertów. Miejsce, które alert wskazuje (wykres instrumentu,
artefakt uruchomienia), MUST być zapisane przy odpaleniu i zwracane z nim, a nie niesione jako link pushu. Push z alarmem
MUST mieć ten sam link co push bez alarmu.

#### Scenario: Push reguły o US100

- **WHEN** reguła ceny US100 z pushem odpala
- **THEN** push linkuje do tego odpalenia, a odpalenie niesie link do wykresu US100
