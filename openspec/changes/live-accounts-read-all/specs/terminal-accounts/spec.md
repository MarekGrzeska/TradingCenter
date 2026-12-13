## MODIFIED Requirements

### Requirement: Ekran pokazuje konto realne osobno od kont demo

Gdy terminal ma skonfigurowany adres procesu konta realnego, ekran rachunku MUST pokazywać wszystkie konta loginu
realnego w osobnej sekcji, odróżnionej od kont demo tak, żeby nie dało się ich pomylić: przy każdym koncie nazwa,
waluta, saldo, środki dostępne i wynik. Konto, na którym system handluje, MUST być oznaczone tekstem, nie samym kolorem.
Sekcja MUST pokazywać otwarte pozycje i zlecenia oczekujące jednego konta naraz: domyślnie konta, na którym system
handluje, a po wyborze operatora — wybranego konta realnego; wybór MUST NOT zmieniać konta, na którym system handluje.
Sekcja MUST odświeżać się cyklicznie i MUST mówić, kiedy ostatnio się to udało; odczyt, który zawiódł, MUST być
powiedziany wprost, a MUST NOT być pokazany jako konto puste. Bez skonfigurowanego adresu sekcji MUST NOT być.

Ekran MUST NOT pozwalać na koncie realnym na korektę salda, przełączenie konta ani złożenie zlecenia.

#### Scenario: Operator otwiera ekran z kontem realnym

- **WHEN** operator otwiera ekran rachunku, a adres procesu konta realnego jest skonfigurowany, a login realny ma dwa
  konta
- **THEN** widzi oba konta realne w osobnej sekcji, z saldem, a konto, na którym system handluje, oznaczone tekstem
- **AND** widzi pozycje i zlecenia oczekujące konta, na którym system handluje
- **AND** sekcja nie oferuje korekty salda ani przełączenia konta

#### Scenario: Operator podgląda inne konto realne

- **WHEN** operator wybiera konto realne, na którym system nie handluje
- **THEN** sekcja pokazuje pozycje i zlecenia oczekujące tego konta i mówi, że system nim nie handluje
- **AND** nie oferuje zamknięcia wszystkiego

#### Scenario: Odczyt konta realnego zawiódł

- **WHEN** odczyt konta realnego kończy się błędem
- **THEN** sekcja mówi to wprost
- **AND** MUST NOT pokazać zera ani pustej listy jako stanu konta realnego

#### Scenario: Konto realne nieskonfigurowane

- **WHEN** adres procesu konta realnego nie jest skonfigurowany
- **THEN** ekran pokazuje wyłącznie konta demo, tak jak przed tą zmianą

### Requirement: Operator zamyka wszystko na koncie realnym z ekranu

Sekcja konta realnego MUST mieć jedno działanie zapisujące: zamknięcie wszystkich pozycji i anulowanie wszystkich zleceń
oczekujących konta, na którym system handluje. Działanie MUST być oferowane tylko wtedy, gdy sekcja pokazuje pozycje
tego konta. Przed wykonaniem MUST zapytać o potwierdzenie, mówiąc, że dotyczy konta realnego, nazywając je i mówiąc, ilu
pozycji oraz zleceń dotyczy. Po wykonaniu MUST pokazać skutek każdej pozycji i każdego zlecenia, a niezamknięte MUST
nazwać z powodem.

#### Scenario: Operator zamyka wszystko

- **WHEN** operator wybiera zamknięcie wszystkiego i potwierdza
- **THEN** ekran pokazuje skutek dla każdej pozycji i każdego zlecenia
- **AND** odświeżona sekcja nie pokazuje już zamkniętych pozycji

#### Scenario: Operator rezygnuje przy potwierdzeniu

- **WHEN** operator wybiera zamknięcie wszystkiego, a potem rezygnuje przy potwierdzeniu
- **THEN** nic nie zostaje wysłane

#### Scenario: Część pozycji nie zamknięta

- **WHEN** moduł odpowiada, że jednej pozycji nie zamknął
- **THEN** ekran nazywa tę pozycję i powód
