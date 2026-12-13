## MODIFIED Requirements

### Requirement: Proces konta realnego stoi na jednym wskazanym koncie

Konfiguracja trybu realnego MUST wskazywać dokładnie jedno konto. Każde żądanie zmieniające rachunek MUST działać na tym
koncie. Żądanie zapisu wskazujące inne konto MUST zostać odmówione z nazwą konta, zanim cokolwiek trafi do dostawcy.
Żądanie czytające rachunek bez wskazania konta MUST działać na koncie skonfigurowanym. Gdy dostawca nie wylicza
wskazanego konta, każde żądanie rachunku MUST być odmową nazywającą konto, a MUST NOT zostać wykonane na koncie, na
którym sesja się otworzyła.

Lista kont MUST domyślnie zawierać wyłącznie konto skonfigurowane. Na wyraźne życzenie wołającego lista MUST zawierać
wszystkie konta loginu realnego, z kontem skonfigurowanym oznaczonym jako aktywne i każdym innym jako nieaktywne.
Odczyt pozycji i zleceń oczekujących MAY wskazać inne konto loginu realnego i wtedy MUST zwrócić stan tego konta, a
MUST NOT przełączyć konta, na którym proces handluje. Konto, którego dostawca nie wylicza, MUST być odmową także przy
odczycie.

#### Scenario: Wołający wskazuje inne konto

- **WHEN** wołający składa zlecenie, wskazując konto inne niż skonfigurowane
- **THEN** moduł odmawia, nazywając konto
- **AND** nic nie trafia do dostawcy

#### Scenario: Skonfigurowanego konta nie ma u dostawcy

- **WHEN** dostawca nie wylicza konta wskazanego w konfiguracji
- **THEN** każde żądanie rachunku jest odmową nazywającą to konto
- **AND** żadne zlecenie nie trafia na inne konto

#### Scenario: Lista kont bez życzenia

- **WHEN** wołający prosi o listę kont bez prośby o wszystkie, a login realny ma trzy konta
- **THEN** odpowiedź zawiera wyłącznie konto skonfigurowane

#### Scenario: Lista wszystkich kont realnych

- **WHEN** wołający prosi o wszystkie konta, a login realny ma trzy konta
- **THEN** odpowiedź zawiera trzy konta z saldem, środkami dostępnymi i wynikiem
- **AND** aktywne jest wyłącznie konto skonfigurowane

#### Scenario: Odczyt pozycji innego konta realnego

- **WHEN** wołający prosi o pozycje, wskazując inne konto loginu realnego
- **THEN** odpowiedź niesie pozycje tego konta
- **AND** zlecenie złożone potem bez wskazania konta trafia na konto skonfigurowane

#### Scenario: Zamknięcie wszystkiego na innym koncie realnym

- **WHEN** wołający prosi o zamknięcie wszystkiego, wskazując konto inne niż skonfigurowane
- **THEN** moduł odmawia, nazywając konto
- **AND** nic nie trafia do dostawcy

#### Scenario: Odczyt konta spoza loginu

- **WHEN** wołający prosi o pozycje, wskazując konto, którego dostawca nie wylicza
- **THEN** moduł odmawia, nazywając konto
