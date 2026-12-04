## Purpose

Jak aplikacja iOS loguje osobę przez Entra i trzyma jej tokeny, tak żeby każdy backend dostał token wystawiony dla
siebie, a aplikację dało się odciąć jedną zmianą w listach wywołujących.

## ADDED Requirements

### Requirement: Aplikacja ma własną rejestrację publicznego klienta

Aplikacja MUST logować się jako własna rejestracja Entra (`app-tradingcenter-ios`), publiczny klient z adresem
powrotu w schemacie aplikacji, bez sekretu. Identyfikator tej rejestracji MUST znaleźć się na listach wywołujących
tylko tych tras, z których aplikacja korzysta: workbench (REST i archiwa), alerty, strategie, gateway demo i gateway
live. Na listach YouTube i Telegrama MUST go nie być. Rekord wywołującego autoryzuje aplikację, a rola autoryzuje osobę.

#### Scenario: Aplikacja pyta o bota Telegrama

- **WHEN** aplikacja z ważnym tokenem `admina` woła trasę `/telegram`
- **THEN** workbench odmawia, bo identyfikatora aplikacji nie ma na liście tej trasy

#### Scenario: Odcięcie telefonu

- **WHEN** identyfikator rejestracji iOS zostaje usunięty z list wywołujących i wdrożony
- **THEN** każde żądanie aplikacji jest odrzucane, a terminal i pocket działają dalej

### Requirement: Logowanie przez PKCE w przeglądarce systemowej

Logowanie MUST przebiegać przez przepływ kodu autoryzacji z PKCE w przeglądarce systemowej. Aplikacja MUST NOT
pokazywać własnego formularza hasła ani osadzać strony logowania w WebView. Odświeżenie, które się nie udało,
MUST wyczyścić zapisane tokeny i pokazać ekran logowania.

#### Scenario: Wygasła sesja

- **WHEN** odświeżenie tokenu kończy się odmową Entra
- **THEN** aplikacja czyści tokeny i pokazuje ekran logowania, a nie błąd źródła

### Requirement: Token dla każdego odbiorcy, w Keychain

Każde żądanie MUST nieść token wystawiony dla odbiorcy, do którego idzie: workbench, gateway demo albo gateway
live. Tokeny i token odświeżający MUST być przechowywane w Keychain, dostępne tylko po odblokowaniu tego urządzenia,
i MUST NOT trafiać do logów, pamięci podręcznej odpowiedzi ani do WebView.

#### Scenario: Ekran konta po ekranie wykresu

- **WHEN** aplikacja woła gateway demo zaraz po odczycie świec z workbencha
- **THEN** żądanie do gatewaya niesie token dla odbiorcy gatewaya, a nie token workbencha

### Requirement: Osoba bez roli widzi ekran braku dostępu

Gdy `GET /me` zwraca pustą listę ról albo workbench odmawia `403`, aplikacja MUST pokazać ekran braku dostępu
z wylogowaniem, a nie puste zakładki. Wylogowanie MUST wyczyścić Keychain i wyrejestrować urządzenie z pushu.

#### Scenario: Gość bez roli

- **WHEN** gość tenanta bez roli loguje się w aplikacji
- **THEN** widzi ekran braku dostępu i przycisk wylogowania
