## ADDED Requirements

### Requirement: Artefakty są czwartym archiwum w aplikacji

Ekran „Archiwa” MUST mieć segment „Artefakty” z listą od najnowszego: tytuł, kolekcja, czas i automatyzacja, z której
artefakt pochodzi. Lista MUST dać się odświeżyć pociągnięciem. Gdy pakiet automatyzacji nie jest zamontowany, segment
MUST to powiedzieć zamiast pokazywać pustą listę. Aplikacja MUST NOT oferować tworzenia, zmiany ani usuwania
artefaktów.

#### Scenario: Nowa analiza na liście

- **WHEN** bieg zapisał artefakt, a operator otwiera segment
- **THEN** artefakt MUST być pierwszy na liście z tytułem i czasem

#### Scenario: Brak pakietu

- **WHEN** trasy automatyzacji nie odpowiadają, bo pakiet nie jest zamontowany
- **THEN** segment MUST pokazać komunikat o braku pakietu

### Requirement: Podgląd artefaktu nie wykonuje jego treści

Dotknięcie artefaktu MUST otwierać podgląd na pełnym ekranie. Treść `html` MUST być renderowana z wyłączonym
JavaScriptem, bez dostępu do plików urządzenia, bez mostu do aplikacji i bez ładowania zasobów z sieci. Treść
`markdown` MUST być renderowana tym samym komponentem co odpowiedzi agenta. Odnośnik w treści MUST otwierać
przeglądarkę systemową dopiero po dotknięciu i MUST NOT nawigować widoku podglądu.

#### Scenario: Strona z rysunkami SVG

- **WHEN** operator otwiera artefakt ze stylem i osadzonymi rysunkami
- **THEN** podgląd MUST pokazać stronę z rysunkami, przewijaną i powiększaną gestem

#### Scenario: Odnośnik do artykułu źródłowego

- **WHEN** operator dotyka odnośnika w treści
- **THEN** adres MUST otworzyć się w przeglądarce systemowej, a podgląd MUST pozostać na artefakcie

### Requirement: Link z powiadomienia otwiera artefakt

Aplikacja MUST obsługiwać link `tradingcenter://artifacts/<id>`: po zalogowaniu MUST otworzyć podgląd tego artefaktu.
Link do artefaktu, którego nie ma, MUST otworzyć listę z komunikatem.

#### Scenario: Push o gotowej analizie

- **WHEN** operator dotyka powiadomienia, którego link wskazuje artefakt
- **THEN** aplikacja MUST otworzyć podgląd tego artefaktu

#### Scenario: Artefakt usunięty przed otwarciem

- **WHEN** link wskazuje artefakt, który został usunięty
- **THEN** aplikacja MUST pokazać listę artefaktów i komunikat, że tego już nie ma
