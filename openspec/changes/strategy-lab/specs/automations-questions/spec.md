## Purpose

Pytania, które bieg automatyzacji zostawia operatorowi, odpowiedzi i wskazówki operatora oraz to, jak następny bieg tej
samej automatyzacji je dostaje. Kanał działa w odstępie biegów: nikt nie czeka na odpowiedź i brak odpowiedzi niczego
nie zatrzymuje.

## ADDED Requirements

### Requirement: Bieg zostawia pytania z wariantami i odpowiedzią domyślną

Pakiet MUST publikować narzędzie `leave_questions`, którym trwający bieg zapisuje pytania do operatora dla swojej
automatyzacji. Każde pytanie MUST nieść treść, od zera do sześciu wariantów odpowiedzi i odpowiedź domyślną: zdanie o
tym, co bieg zrobi, jeśli operator nie odpowie. Pytanie bez odpowiedzi domyślnej MUST zostać odrzucone. Bieg MUST móc
zostawić najwyżej tyle pytań, ile wynosi sufit na bieg (domyślnie 5); wywołanie, które by go przekroczyło, MUST zostać
odrzucone w całości z nazwą sufitu. Pytanie MUST pamiętać bieg, który je zostawił, i MUST NOT dać się zmienić po
zapisie.

#### Scenario: Trzy pytania z biegu

- **WHEN** trwający bieg zapisuje trzy pytania, każde z wariantami i odpowiedzią domyślną
- **THEN** trzy pytania MUST być otwarte przy automatyzacji tego biegu i MUST wskazywać ten bieg

#### Scenario: Szóste pytanie

- **WHEN** bieg, który zostawił już cztery pytania, zapisuje dwa kolejne przy suficie 5
- **THEN** wywołanie MUST zostać odrzucone z nazwą sufitu i MUST NOT powstać żadne z dwóch pytań

#### Scenario: Pytanie bez odpowiedzi domyślnej

- **WHEN** bieg zapisuje pytanie bez zdania o tym, co zrobi bez odpowiedzi
- **THEN** zapis MUST zostać odrzucony z powodem przy tym pytaniu

#### Scenario: Bieg zakończony

- **WHEN** wywołanie podaje numer biegu, który już się zakończył
- **THEN** zapis MUST zostać odrzucony, a pytanie MUST NOT powstać

### Requirement: Operator odpowiada, pomija albo zmienia odpowiedź, dopóki bieg jej nie odebrał

Operator MUST móc odpowiedzieć na otwarte pytanie wybranym wariantem, własnym tekstem albo jednym i drugim, oraz
pytanie pominąć, co oznacza zgodę na odpowiedź domyślną. Odpowiedź bez wariantu i bez tekstu MUST zostać odrzucona.
Odpowiedź i pominięcie MUST dać się zmienić, dopóki nie zostały utrwalone jako odebrane przez bieg. Po utrwaleniu
zmiana MUST zostać odrzucona z numerem biegu, który odpowiedź odebrał. Pytanie MUST pamiętać, kiedy i skąd przyszła
odpowiedź: z terminala, z aplikacji iOS albo z narzędzi operatora.

#### Scenario: Odpowiedź wariantem

- **WHEN** operator wybiera drugi z trzech wariantów otwartego pytania
- **THEN** pytanie MUST mieć stan odpowiedzi z tym wariantem i MUST NOT być już otwarte

#### Scenario: Zmiana odpowiedzi przed nocą

- **WHEN** operator odpowiedział rano, a wieczorem, przed następnym biegiem, wybiera inny wariant
- **THEN** pytanie MUST nieść nową odpowiedź

#### Scenario: Odpowiedź po odebraniu

- **WHEN** operator próbuje zmienić odpowiedź, którą odebrał zakończony powodzeniem bieg 42
- **THEN** zmiana MUST zostać odrzucona z numerem biegu 42

### Requirement: Operator dopisuje wskazówkę bez pytania

Operator MUST móc zapisać dla istniejącej automatyzacji wskazówkę: tekst dla jej następnego biegu, niezwiązany z żadnym
pytaniem. Wskazówka nieodebrana MUST dać się usunąć. Automatyzacja MUST móc mieć najwyżej 20 nieodebranych wskazówek;
kolejna MUST zostać odrzucona z tym powodem.

#### Scenario: Wskazówka dla następnej nocy

- **WHEN** operator zapisuje wskazówkę „przez tydzień tylko złoto i ropa” dla automatyzacji `lab-koncepcje`
- **THEN** wskazówka MUST czekać na następny bieg tej automatyzacji

#### Scenario: Automatyzacja nie istnieje

- **WHEN** zapis wskazuje nazwę, której nie nosi żadna automatyzacja
- **THEN** zapis MUST zostać odrzucony z powodem przy nazwie

### Requirement: Następny bieg dostaje odpowiedzi i wskazówki raz

Pakiet MUST publikować narzędzie `read_operator_input`, którym trwający bieg czyta dla swojej automatyzacji:
odpowiedzi i pominięcia jeszcze nieodebrane, wskazówki jeszcze nieodebrane, pytania wygasłe jeszcze nieodebrane oraz
pytania wciąż otwarte, każde z odpowiedzią domyślną i wiekiem. Odczyt MUST oznaczyć odpowiedzi, pominięcia, wskazówki
i pytania wygasłe jako wzięte przez ten bieg, a ponowny odczyt w tym samym biegu MUST oddać to samo. Gdy bieg kończy
się stanem `completed`, oznaczenie MUST zostać utrwalone. Gdy kończy się inaczej, oznaczenie MUST zniknąć, a następny
bieg MUST dostać te same pozycje. Bieg MUST NOT dostać pozycji innej automatyzacji.

#### Scenario: Odpowiedź trafia do następnego biegu

- **WHEN** operator odpowiedział na dwa pytania i dopisał wskazówkę, a następny bieg tej automatyzacji woła odczyt
- **THEN** odczyt MUST zawierać dwie odpowiedzi i wskazówkę
- **AND** bieg po nim MUST ich już nie dostać, jeśli ten zakończył się powodzeniem

#### Scenario: Drugi odczyt w tym samym biegu

- **WHEN** bieg woła odczyt dwa razy
- **THEN** oba odczyty MUST zawierać te same pozycje

#### Scenario: Bieg, który odebrał, padł

- **WHEN** bieg odczytał odpowiedź, a potem zakończył się jako nieudany z powodem `timeout`
- **THEN** następny bieg tej automatyzacji MUST dostać tę odpowiedź w swoim odczycie

#### Scenario: Inna automatyzacja

- **WHEN** operator odpowiedział na pytanie automatyzacji `lab-backtesty`, a odczyt woła bieg `lab-koncepcje`
- **THEN** odczyt MUST NOT zawierać tej odpowiedzi

### Requirement: Pytanie bez odpowiedzi wygasa i nie przepada

Otwarte pytanie starsze niż okres ważności (domyślnie 7 dni) MUST być traktowane jako wygasłe: MUST NOT przyjmować
odpowiedzi i MUST zostać dostarczone biegowi raz, jako wygasłe, razem z odpowiedzią domyślną. Ekrany MUST pokazywać
je jako wygasłe, nie jako otwarte. Otwarte pytania usuniętej automatyzacji MUST zostać zamknięte jako wycofane, a
pytania i odpowiedzi MUST pozostać czytelne pod jej nazwą.

#### Scenario: Pytanie sprzed ośmiu dni

- **WHEN** bieg woła odczyt, a przy jego automatyzacji jest pytanie bez odpowiedzi sprzed ośmiu dni
- **THEN** odczyt MUST zawierać to pytanie jako wygasłe, z odpowiedzią domyślną
- **AND** próba odpowiedzi operatora na to pytanie MUST zostać odrzucona z powodem „wygasło”

#### Scenario: Automatyzacja usunięta

- **WHEN** operator usuwa automatyzację, która ma dwa otwarte pytania
- **THEN** oba MUST mieć stan wycofania i MUST NOT przyjmować odpowiedzi

### Requirement: Kto pyta, a kto odpowiada, rozstrzyga rola

`leave_questions` i `read_operator_input` MUST być przyjmowane wyłącznie od runnera, dla trwającego biegu, którego
profil wymienia to narzędzie. Odpowiedź, pominięcie, zapis i usunięcie wskazówki MUST być przyjmowane przez kontrakt REST
od roli działań operatora i przez narzędzia od roli piszących. Rozmowa workbencha MUST NOT dostać narzędzi pytań ani
wskazówek. Runner MUST NOT móc odpowiedzieć na pytanie ani zapisać wskazówki. Lista pytań MUST być dostępna każdemu, kto czyta pakiet, i MUST dać
się zawęzić po automatyzacji, biegu i stanie. Lista automatyzacji MUST nieść przy każdej liczbę otwartych pytań.

#### Scenario: Aplikacja iOS odpowiada

- **WHEN** aplikacja iOS wysyła odpowiedź na otwarte pytanie przez kontrakt REST
- **THEN** odpowiedź MUST zostać przyjęta i zapisana jako dana z aplikacji iOS

#### Scenario: Bieg odpowiada sam sobie

- **WHEN** runner woła narzędzie odpowiedzi na pytanie
- **THEN** wywołanie MUST zostać odrzucone, a pytanie MUST pozostać otwarte

#### Scenario: Narzędzie poza profilem

- **WHEN** runner woła `leave_questions` dla biegu, którego profil nie wymienia tego narzędzia
- **THEN** wywołanie MUST zostać odrzucone

#### Scenario: Licznik na liście

- **WHEN** automatyzacja ma trzy otwarte pytania i jedno z odpowiedzią
- **THEN** jej pozycja na liście automatyzacji MUST nieść liczbę 3
