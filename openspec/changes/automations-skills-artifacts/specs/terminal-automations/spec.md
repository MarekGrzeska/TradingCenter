## ADDED Requirements

### Requirement: Zakładka „Automations” pokazuje automatyzacje, skille i biegi

Terminal MUST mieć zakładkę „Automations” z trzema widokami: automatyzacje (nazwa, skill, wyzwalacze, stan włączenia,
ostatni bieg z wynikiem i czasem), skille (nazwa, opis, numer i autor ostatniej rewizji) oraz biegi (automatyzacja,
źródło uruchomienia, stan, czas trwania, powód zakończenia, odnośniki do artefaktów). Zakładka MUST pokazywać stan
runnera z trasy stanu pakietu. Gdy pakiet automatyzacji nie jest zamontowany, zakładka MUST to powiedzieć zamiast
pokazywać pustą listę.

#### Scenario: Bieg nieudany

- **WHEN** ostatni bieg automatyzacji skończył się porażką z powodem `timeout`
- **THEN** wiersz automatyzacji MUST pokazywać porażkę i ten powód

#### Scenario: Runner niepołączony

- **WHEN** trasa stanu mówi, że runner nie pytał od dziesięciu minut
- **THEN** zakładka MUST pokazywać to ostrzeżenie nad listą

### Requirement: Operator tworzy i uruchamia automatyzację z formularza

Terminal MUST pozwalać utworzyć, zmienić, włączyć, wyłączyć i usunąć automatyzację: wybór skilla z magazynu, narzędzi
ze zbioru dozwolonego w biegach, harmonogramu, limitu czasu i wartości domyślnych wejścia. Odmowa zapisu MUST być
pokazana przy polu, którego dotyczy. „Uruchom teraz” MUST pytać o wejście zgodne ze schematem automatyzacji i
pokazywać powstały bieg.

#### Scenario: Uruchomienie ręczne

- **WHEN** operator wybiera „Uruchom teraz” i podaje adres artykułu
- **THEN** na liście biegów MUST pojawić się bieg w kolejce ze źródłem „operator”

#### Scenario: Odmowa z powodu narzędzia

- **WHEN** pakiet odrzuca zapis z powodu narzędzia spoza dozwolonego zbioru
- **THEN** formularz MUST pokazać powód przy liście narzędzi

### Requirement: Operator czyta i zapisuje skill jako tekst

Terminal MUST pokazywać treść `SKILL.md` i pliki wybranej rewizji oraz listę rewizji z autorem i czasem. Operator MUST
móc zapisać zmienioną treść jako nową rewizję. Rewizja zapisana przez agenta MUST być oznaczona.

#### Scenario: Zapis nowej rewizji

- **WHEN** operator zmienia treść skilla i zapisuje
- **THEN** lista rewizji MUST pokazać nową rewizję na górze z autorem „operator”

### Requirement: Zakładka „Artifacts” pokazuje artefakty bez wykonywania ich treści

Terminal MUST mieć zakładkę „Artifacts” z listą artefaktów od najnowszego (tytuł, kolekcja, czas, autor, automatyzacja)
i filtrem po kolekcji, oraz podglądem wybranego artefaktu. Zakładka MUST być adresowalna z identyfikatorem artefaktu.
Podgląd artefaktu `html` MUST renderować treść w odizolowanej ramce, w której skrypty nie są wykonywane, treść nie ma
dostępu do strony terminala ani jej danych logowania i żaden zasób nie jest ładowany z sieci. Odnośnik w treści MUST
otwierać się w nowej karcie. Operator MUST móc usunąć artefakt po potwierdzeniu.

#### Scenario: Wejście z linku

- **WHEN** operator otwiera adres zakładki z identyfikatorem artefaktu
- **THEN** terminal MUST pokazać podgląd tego artefaktu

#### Scenario: Artefakt ze skryptem w treści

- **WHEN** podgląd dostaje treść zawierającą skrypt
- **THEN** skrypt MUST NOT zostać wykonany

#### Scenario: Artefakt usunięty

- **WHEN** adres wskazuje artefakt, którego już nie ma
- **THEN** terminal MUST powiedzieć, że artefakt nie istnieje, i pokazać listę

### Requirement: Reguła alertu pokazuje i ustawia automatyzację

Formularz reguły w zakładce „Alerts” MUST pozwalać wskazać automatyzację do uruchomienia i przepis na jej wejście z
pól odpalenia. Wiersz reguły MUST pokazywać, że reguła uruchamia automatyzację. Historia odpaleń MUST pokazywać stan
uruchomienia obok stanu Telegrama i push, z powodem odmowy i odnośnikiem do biegu.

#### Scenario: Odpalenie uruchomiło bieg

- **WHEN** odpalenie reguły uruchomiło automatyzację
- **THEN** wiersz historii MUST pokazywać „uruchomiono” z odnośnikiem do biegu

#### Scenario: Uruchomienie odmówione

- **WHEN** pakiet automatyzacji odmówił z powodu sufitu dziennego
- **THEN** wiersz historii MUST pokazywać odmowę z tym powodem
