## ADDED Requirements

### Requirement: Skill jest nazwą, opisem i niezmiennymi rewizjami

Skill MUST mieć stałą nazwę (małe litery, cyfry, myślniki), opis i co najmniej jedną rewizję. Rewizja MUST nieść treść
`SKILL.md`, pliki skilla, autora i czas, oraz kolejny numer w obrębie skilla. Zapis skilla MUST tworzyć nową rewizję;
istniejąca rewizja MUST NOT być zmieniana ani usuwana, dopóki istnieje skill.

#### Scenario: Zmiana treści skilla

- **WHEN** operator zapisuje zmienioną treść skilla, który ma rewizję 3
- **THEN** MUST powstać rewizja 4, a rewizja 3 MUST zostać odczytywalna bez zmian

#### Scenario: Zapis bez zmiany

- **WHEN** zapis niesie treść i pliki identyczne z najnowszą rewizją
- **THEN** nowa rewizja MUST NOT powstać, a odpowiedź MUST wskazać istniejącą

### Requirement: Pliki skilla są tekstem w granicach

Rewizja MAY nieść pliki pod względnymi ścieżkami. Plik MUST być tekstem UTF-8 nie większym niż 256 kB, a rewizja MUST
NOT przekraczać 2 MB łącznie. Ścieżka MUST NOT wychodzić poza katalog skilla. Zapis naruszający którąkolwiek granicę
MUST zostać odrzucony w całości, z powodem nazywającym plik.

#### Scenario: Ścieżka poza katalogiem

- **WHEN** zapis niesie plik o ścieżce `../CLAUDE.md`
- **THEN** zapis MUST zostać odrzucony i żadna rewizja MUST NOT powstać

#### Scenario: Plik binarny

- **WHEN** zapis niesie plik, którego treść nie jest poprawnym UTF-8
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym ten plik

### Requirement: Skill zapisuje tylko operator i jego klient przy biurku

Tworzenie, zmiana i usuwanie skilla MUST być przyjmowane wyłącznie od aplikacji z listy piszących pakietu. Aplikacja
agenta na serwerze MUST NOT znajdować się na tej liście, a jej próba zapisu MUST zostać odrzucona przez pakiet,
niezależnie od ustawień klienta. Odczyt skilla MUST być dostępny każdemu wołającemu narzędzi pakietu.

#### Scenario: Agent na serwerze próbuje zmienić skill

- **WHEN** narzędzie zapisu skilla woła aplikacja agenta na serwerze
- **THEN** wywołanie MUST zostać odrzucone, a skill MUST pozostać bez nowej rewizji

#### Scenario: Claude Code przy biurku zapisuje skill

- **WHEN** narzędzie zapisu skilla woła aplikacja operatora przy biurku
- **THEN** MUST powstać rewizja z autorem `agent`

### Requirement: Usunięcie skilla nie osieroca automatyzacji ani historii

Skill, na który wskazuje automatyzacja, MUST NOT dać się usunąć; odmowa MUST nazwać te automatyzacje. Biegi, które
użyły usuniętego skilla, MUST zachować jego nazwę i numer rewizji.

#### Scenario: Usunięcie skilla używanego przez automatyzację

- **WHEN** operator usuwa skill, który wskazuje automatyzacja „PSV rano”
- **THEN** usunięcie MUST zostać odrzucone z nazwą tej automatyzacji
