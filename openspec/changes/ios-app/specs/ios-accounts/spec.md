## Purpose

Konto na telefonie: pozycje i wynik kont demo i live, w rytmie, który nie zjada budżetu zapytań dostawcy, oraz jedno
wyjście awaryjne na koncie live, nigdy zlecenie.

## ADDED Requirements

### Requirement: Odczyt kont tylko na pierwszym planie, rzadziej niż terminal

Zakładka Konto MUST pokazywać konta demo, kapitał, depozyt i otwarte pozycje z wynikiem. Konto live MUST być
pokazywane osobno, jeśli aplikacja została zbudowana z jego adresem. Odpytywanie MUST odbywać się tylko wtedy, gdy
zakładka jest widoczna i aplikacja jest na pierwszym planie, nie częściej niż co 10 sekund. Przeciągnięcie listy
w dół MUST odczytać od razu.

#### Scenario: Konto w tle

- **WHEN** aplikacja jest w tle albo otwarta jest inna zakładka
- **THEN** aplikacja nie wysyła żadnego żądania do gatewaya

### Requirement: Telefon nie składa zleceń

Aplikacja MUST NOT oferować otwarcia, zmiany ani zamknięcia pojedynczej pozycji i MUST NOT składać zleceń na żadnym
koncie. Zapisami w aplikacji MUST być tylko dwie akcje: przełączenie aktywnego konta demo i zamknięcie wszystkiego
na koncie live. Zlecenia pozostają domeną agenta i zespołów, w granicach gatewaya.

#### Scenario: Szukanie przycisku kupna

- **WHEN** operator przegląda Konto, Rynek i Agenta
- **THEN** żaden ekran nie ma akcji złożenia zlecenia, a gateway live dalej odmawia każdego zlecenia z tokenu aplikacji

### Requirement: Każdy zapis na koncie wymaga Face ID

Przełączenie aktywnego konta demo i zamknięcie wszystkiego na live MUST zostać poprzedzone uwierzytelnieniem
biometrycznym urządzenia (Face ID albo kod urządzenia). Odmowa albo anulowanie MUST NOT wysłać żądania. Bez sieci
obie akcje MUST być zablokowane.

#### Scenario: Face ID odrzucone

- **WHEN** uwierzytelnienie biometryczne się nie udaje
- **THEN** żądanie zamknięcia nie zostaje wysłane, a ekran mówi, że nic nie zamknięto

### Requirement: Zamknięcie wszystkiego mówi, co zamknie, i co się stało

Przed zamknięciem wszystkiego aplikacja MUST pokazać pytanie z liczbą pozycji i zleceń oczekujących oraz z ich listą,
oznaczone jako prawdziwe pieniądze. Po wywołaniu MUST pokazać skutek każdej pozycji i każdego zlecenia osobno, tak
jak odpowiada gateway live, z nazwaniem tych, których nie zamknięto.

#### Scenario: Jedna pozycja odmówiona

- **WHEN** gateway live zamyka dwie z trzech pozycji, a jednej dostawca odmawia
- **THEN** aplikacja pokazuje dwie zamknięte i jedną niezamkniętą z powodem, a lista pozycji jest odczytana od nowa
