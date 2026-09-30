## MODIFIED Requirements

### Requirement: Źródło jest wpisem, a nie kodem

Źródło newsów MUST być opisane danymi: stałym identyfikatorem, adresem feedu, nazwą wydawcy do
wyświetlenia, odstępem pobierania, flagą włączenia i sposobem zdobycia pełnego tekstu
(`social-data-news-body`). Dołożenie, usunięcie, wyłączenie albo zmiana adresu źródła RSS MUST NOT
wymagać zmiany schematu przechowywania, kontraktu ani kodu pobierania.

Identyfikator jest tym, pod czym zapisany jest news i stan źródła, więc MUST być stały między
wdrożeniami, a nie nazwą do wyświetlenia.

Źródło wyłączone MUST NOT być pobierane i MUST NOT być wydawane przez kontrakt, ani ono, ani jego newsy.
To, co z niego zebrano, MUST zostać w archiwum na zasadach retencji. Wyłączenie jest odwracalne jedną
zmianą wpisu, a nie usunięciem.

#### Scenario: Dołożenie feedu

- **WHEN** do listy źródeł dochodzi nowy wpis z adresem feedu RSS
- **THEN** po wdrożeniu pakiet MUST zacząć go pobierać
- **AND** schemat, kontrakt i pozostałe źródła MUST zostać bez zmian

#### Scenario: Wyłączenie źródła

- **WHEN** wpis źródła zostaje wyłączony
- **THEN** pakiet MUST przestać je pobierać, a jego wcześniej zebrane newsy MUST zostać w archiwum

#### Scenario: Ponowne włączenie

- **WHEN** wyłączone źródło zostaje włączone z powrotem
- **THEN** pakiet MUST znów je pobierać, a jego zachowane newsy MUST być znów wydawane

### Requirement: Zapisywane jest wszystko, co feed niesie, w języku źródła

Pakiet MUST NOT filtrować newsów przy zbiorze, ani słowami kluczowymi, ani modelem. Zawężanie jest
sprawą odczytu. Tytuł i lead MUST być zapisane w języku, w którym podało je źródło, jako czysty
tekst bez znaczników i z rozwiniętymi encjami. Gdy feed niesie więcej niż lead — pełną treść artykułu
albo dłuższy fragment — pakiet MUST zapisać ją osobno, jako tekst z zachowanymi akapitami, w granicy
rozsądnego rozmiaru. Gdy feed niesie sam lead, treść MUST być pusta, a nie powtórzeniem leadu. Przy newsie
MUST być przechowany adres oryginału i nazwa wydawcy. Gdy feed agreguje cudze artykuły, wydawcą jest
ten, kto artykuł napisał, a nie agregator.

Dopełnianie treści spoza feedu — z API źródła albo ze strony artykułu — należy do
`social-data-news-body` i odbywa się wyłącznie na zasadach, które tam stoją.

#### Scenario: News spoza tematu

- **WHEN** feed ogólny wydaje news niezwiązany z Bliskim Wschodem
- **THEN** pakiet MUST go zapisać tak samo jak każdy inny

#### Scenario: Lead ze znacznikami

- **WHEN** feed wydaje lead ze znacznikami HTML i zakodowanymi encjami
- **THEN** zapisany lead MUST być czystym tekstem z rozwiniętymi encjami

#### Scenario: Feed niesie całą treść

- **WHEN** feed wydaje pozycję z treścią w kilku akapitach
- **THEN** zapisana treść MUST zachować podział na akapity
- **AND** lead MUST być krótszy od treści i MUST NOT być jej kopią

#### Scenario: Feed niesie tylko lead

- **WHEN** feed wydaje pozycję z samym krótkim opisem
- **THEN** treść MUST być pusta, a lead MUST być zapisany
