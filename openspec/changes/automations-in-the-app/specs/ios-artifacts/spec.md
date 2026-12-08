## MODIFIED Requirements

### Requirement: Artefakty są czwartym archiwum w aplikacji

Ekran „Archiwa” MUST mieć segment „Artefakty” z listą: tytuł, kolekcja, czas i automatyzacja, z której artefakt
pochodzi. Lista MUST dać się odświeżyć pociągnięciem i MUST mieć pole wyszukiwania (tytuł i streszczenie), filtr
kolekcji, filtr automatyzacji i wybór kolejności: od najnowszego (domyślnie) albo od najstarszego. Wyszukiwanie i
filtry MUST być wykonywane przez pakiet, a nie na już pobranej stronie listy. Gdy pakiet automatyzacji nie jest
zamontowany, segment MUST to powiedzieć zamiast pokazywać pustą listę. Aplikacja MUST NOT oferować tworzenia ani
zmiany artefaktów.

#### Scenario: Nowa analiza na liście

- **WHEN** bieg zapisał artefakt, a operator otwiera segment
- **THEN** artefakt MUST być pierwszy na liście z tytułem i czasem

#### Scenario: Brak pakietu

- **WHEN** trasy automatyzacji nie odpowiadają, bo pakiet nie jest zamontowany
- **THEN** segment MUST pokazać komunikat o braku pakietu

#### Scenario: Szukanie starszej analizy

- **WHEN** operator wybiera kolekcję `psv-us100` i wpisuje „FOMC”
- **THEN** lista MUST nieść tylko artefakty tej kolekcji, których tytuł albo streszczenie zawiera to słowo

## ADDED Requirements

### Requirement: Usunięcie artefaktu za Face ID

Wiersz listy artefaktów MUST dać się usunąć gestem przesunięcia. Usunięcie MUST wymagać potwierdzenia biometrią
urządzenia tuż przed wysłaniem; odmowa biometrii MUST NOT wysyłać niczego. Po potwierdzeniu pakietu wiersz MUST zniknąć
z listy; odmowa pakietu MUST być pokazana, a wiersz MUST zostać.

#### Scenario: Usunięcie próbnego artefaktu

- **WHEN** operator przesuwa wiersz, wybiera „Usuń” i potwierdza Face ID
- **THEN** artefakt MUST zostać usunięty w pakiecie i zniknąć z listy

#### Scenario: Face ID odrzucone

- **WHEN** biometria nie potwierdza operatora
- **THEN** żądanie usunięcia MUST NOT zostać wysłane, a wiersz MUST zostać

### Requirement: Link do artefaktu w rozmowie otwiera podgląd

W odpowiedzi agenta link `tradingcenter://artifacts/<id>` MUST być pokazany jako dotykalny i MUST otwierać podgląd
tego artefaktu, jak link z powiadomienia. Każdy inny adres w odpowiedzi MUST zostać zwykłym tekstem.

#### Scenario: Agent podaje analizę

- **WHEN** operator dotyka linku do artefaktu w odpowiedzi agenta
- **THEN** aplikacja MUST otworzyć podgląd tego artefaktu

#### Scenario: Obcy adres

- **WHEN** odpowiedź agenta zawiera adres `https://…`
- **THEN** adres MUST być pokazany jako tekst i MUST NOT dać się dotknąć
