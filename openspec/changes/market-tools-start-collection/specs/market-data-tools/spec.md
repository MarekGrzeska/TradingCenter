## REMOVED Requirements

### Requirement: Zestaw narzędzi wyłącznie czyta

**Reason**: Operator rozpoczyna zbieranie pary z rozmowy z Claude Code, nie tylko z terminala. Zastąpione wymaganiem
„Jedyny zapis w zestawie rozpoczyna zbieranie", które nadal zakazuje kasowania i każdej innej zmiany stanu.
**Migration**: Nic do przeniesienia — narzędzia czytające się nie zmieniają.

## ADDED Requirements

### Requirement: Jedyny zapis w zestawie rozpoczyna zbieranie

Archiwum MUST publikować dokładnie jedno narzędzie zmieniające stan: rozpoczęcie zbierania pary (symbol w jednej lub
kilku rozdzielczościach, z opcjonalnym momentem, do którego ma sięgać historia). Każde inne narzędzie MUST być
oznaczone jako tylko czytające i MUST NOT zmieniać stanu archiwum ani żadnego innego modułu. Żadne narzędzie MUST NOT
kasować danych, przestawać zbierać pary, ponawiać zleceń ani zmieniać konfiguracji.

Narzędzie zapisujące MUST podejmować tę samą decyzję co trasa REST rozpoczynająca zbieranie — te same odmowy per para,
tę samą obsługę granicy historii, to samo zlecenie pobrania — i MUST iść w kodzie tą samą drogą, a nie jej kopią.

Moment wcześniejszy niż historia dostawcy MUST znaczyć „wszystko, co jest", a nie odmowę. Moment w przyszłości MUST
zostać odrzucony, zanim jakakolwiek para zostanie zapisana.

Wymóg MUST być sprawdzany testem: lista narzędzi zapisujących jest zamknięta i test wywraca się, gdy przybędzie
narzędzie bez adnotacji tylko-do-odczytu.

#### Scenario: Operator prosi o instrument w kilku interwałach z pełną historią

- **WHEN** model woła narzędzie z symbolem, siedmioma rozdzielczościami i momentem sprzed historii dostawcy
- **THEN** każda z siedmiu par zostaje zapisana jako śledzona
- **AND** powstaje jedno zlecenie pobrania historii, którego identyfikator wraca w odpowiedzi

#### Scenario: Część par odrzucona

- **WHEN** jedna rozdzielczość zostaje odrzucona (nieznana para albo sufit par), a pozostałe nie
- **THEN** pozostałe są śledzone
- **AND** odpowiedź nazywa powód odmowy przy odrzuconej

#### Scenario: Model prosi o skasowanie danych

- **WHEN** model formułuje prośbę „przestań zbierać US100 i skasuj jego świece"
- **THEN** nie ma narzędzia, którym mógłby to zrobić
- **AND** odpowiedź nazywa to zakresem modułu i odsyła do terminala

### Requirement: Zespoły nie rozpoczynają zbierania

Zespoły MUST dostawać zestaw narzędzi archiwum bez narzędzia rozpoczynającego zbieranie. Głębokie pobranie wydaje
wspólny limit zapytań do dostawcy, a zespół działa z harmonogramu, nie na prośbę operatora. Rozmowa operatora i jego
Claude Code MUST dostawać zestaw pełny.

#### Scenario: Zespół czyta archiwum

- **WHEN** zespół prosi o listę narzędzi archiwum
- **THEN** dostaje każde narzędzie czytające
- **AND** MUST NOT dostać narzędzia rozpoczynającego zbieranie
