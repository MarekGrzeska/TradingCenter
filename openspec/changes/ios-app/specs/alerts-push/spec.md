## Purpose

Push na iPhone'a jako drugi kanał doręczenia alertów, obok Telegrama: rejestr urządzeń operatora, wysyłka wprost do
Apple Push Notification service i link otwierający w aplikacji to, czego dotyczy alert.

## ADDED Requirements

### Requirement: Urządzenie rejestruje się i wyrejestrowuje

Pakiet alertów MUST przyjmować rejestrację urządzenia iOS (token APNs, środowisko `sandbox` albo `production`, wersja
aplikacji) od zalogowanej osoby z rolą `admin`. Ten sam token zarejestrowany ponownie MUST odświeżyć istniejący
wpis, a nie utworzyć drugi. Wyrejestrowanie MUST wyłączyć urządzenie. Urządzenie wyłączone MUST NOT dostawać pushy.

#### Scenario: Ponowna rejestracja po aktualizacji aplikacji

- **WHEN** aplikacja rejestruje ten sam token z nową wersją
- **THEN** w rejestrze jest jedno urządzenie z nową wersją i czasem ostatniej rejestracji

#### Scenario: Viewer próbuje zarejestrować urządzenie

- **WHEN** osoba z rolą `viewer` wysyła rejestrację
- **THEN** pakiet odmawia, a rejestr się nie zmienia

### Requirement: Push jest kanałem reguły obok Telegrama

Reguła MUST móc mieć włączony push niezależnie od odbiorcy w Telegramie. Odpalenie reguły z włączonym pushem MUST
zostać wysłane do każdego aktywnego urządzenia, a wynik pushu MUST być zapisany przy odpaleniu osobno od wyniku
Telegrama. Niepowodzenie jednego kanału MUST NOT wstrzymać drugiego. Push MUST podlegać temu samemu sufitowi wysyłek
na godzinę co reguła.

#### Scenario: Telegram padł, push doszedł

- **WHEN** brama Telegrama odmawia, a APNs przyjmuje push
- **THEN** odpalenie ma zapisane: push doręczony, Telegram nieudany z powodem

### Requirement: Treść pushu prowadzi do miejsca alertu

Push MUST mieć tytuł z nazwą reguły, treść skróconą do 150 znaków i link aplikacji, który otwiera wykres instrumentu
z alertu, a dla alertu bez instrumentu jego odpalenie w zakładce Sygnały. Push MUST NOT nieść tokenów, kwot konta live
ani treści dłuższej niż skrót.

#### Scenario: Alert strefy na US100

- **WHEN** operator dotyka pushu „US100 w strefie popytu”
- **THEN** aplikacja otwiera wykres US100 na interwale z reguły

### Requirement: Bez konfiguracji APNs pakiet działa dalej

Gdy brakuje któregokolwiek z ustawień APNs (klucz, jego identyfikator, zespół, temat), pakiet MUST startować,
przyjmować rejestracje i zapisywać push jako niedoręczalny z powodem „brak APNs”. Trasa stanu MUST mówić, że push
jest wyłączony. Klucz MUST NOT trafić do logu ani odpowiedzi.

#### Scenario: Wdrożenie bez klucza APNs

- **WHEN** pakiet startuje bez ustawień APNs, a reguła z pushem odpala
- **THEN** Telegram doręcza jak dotąd, a push jest zapisany z powodem „brak APNs”

### Requirement: Nieważny token wyłącza urządzenie

Odpowiedź APNs oznaczająca nieważny albo wyrejestrowany token MUST wyłączyć urządzenie z zapisanym powodem. Błąd
przejściowy MUST być ponowiony w oknie ponowień pakietu, a potem zapisany jako nieudany.

#### Scenario: Aplikacja odinstalowana

- **WHEN** APNs odpowiada, że token nie jest już ważny
- **THEN** urządzenie zostaje wyłączone, a następne odpalenia go pomijają
