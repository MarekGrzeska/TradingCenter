## ADDED Requirements

### Requirement: Kontrakt REST służy ekranom operatora

Pakiet MUST udostępniać pod `/automations` kontrakt REST dla terminala i aplikacji iOS: odczyt i zapis skilli, odczyt
i zapis automatyzacji, uruchomienie i anulowanie biegu, listę i szczegóły biegów, listę, treść i usunięcie artefaktów
oraz katalog tego, z czego automatyzację można złożyć (skille, zbiór narzędzi dozwolonych w biegach, style
artefaktów). Kontrakt MUST być publikowany jako OpenAPI, z którego generowane są typy obu klientów.

#### Scenario: Terminal czyta listę automatyzacji

- **WHEN** terminal prosi o listę automatyzacji
- **THEN** odpowiedź MUST nieść każdą automatyzację z jej ostatnim biegiem i jego stanem

#### Scenario: Treść artefaktu

- **WHEN** klient prosi o treść artefaktu
- **THEN** odpowiedź MUST nieść treść jako dane wraz z rodzajem, a MUST NOT być dokumentem serwowanym do wykonania w
  kontekście strony klienta

### Requirement: Wołający są sprawdzani przez pakiet, w trzech rolach

Pakiet MUST prowadzić własny rekord wołających, oparty na identyfikatorze aplikacji z tokenu. MUST rozróżniać trzy
role: ekrany operatora (kontrakt REST), piszących (zapis skilli, automatyzacji i artefaktów bez biegu przez
narzędzia) oraz runnera (odbiór i zakończenie biegu, zapis artefaktu z biegu). Rola MUST być sprawdzana po stronie
pakietu przy każdym wywołaniu, niezależnie od ustawień klienta. Uruchomienie zgłaszane przez pakiet alertów MUST być
przyjmowane wyłącznie z wnętrza procesu i MUST być odrzucane, gdy przychodzi z zewnątrz.

#### Scenario: Uruchomienie w imieniu reguły z internetu

- **WHEN** żądanie spoza procesu zgłasza uruchomienie z kluczem źródła odpalenia alertu
- **THEN** żądanie MUST zostać odrzucone, a bieg MUST NOT powstać

#### Scenario: Terminal uruchamia ręcznie

- **WHEN** aplikacja terminala woła uruchomienie biegu na trasie operatora
- **THEN** bieg MUST powstać ze źródłem `operator`

### Requirement: Powierzchnia narzędziowa dzieli odczyt, pisanie i wykonanie

Pakiet MUST udostępniać pod `/automations/mcp` narzędzia: odczytu (lista i treść skilli, lista automatyzacji, lista i
szczegóły biegów, lista i treść artefaktów), pisania (zapis skilla, zapis automatyzacji, uruchomienie automatyzacji,
zapis artefaktu) oraz wykonania (odbiór biegu, zakończenie biegu). Narzędzia odczytu MUST być dostępne każdemu
wołającemu narzędzi. Narzędzia MUST nieść adnotacje odróżniające odczyt od zapisu. Powierzchnia MUST NOT zawierać
narzędzia usuwającego skill, automatyzację, bieg ani artefakt.

#### Scenario: Agent na serwerze czyta artefakt

- **WHEN** sesja agenta na serwerze woła narzędzie odczytu treści artefaktu
- **THEN** MUST dostać treść i opis artefaktu

#### Scenario: Usuwanie przez narzędzie

- **WHEN** przeszukuje się powierzchnię narzędziową pakietu
- **THEN** MUST NOT znaleźć się w niej żadne narzędzie usuwające

### Requirement: Trasa stanu mówi, co działa, a czego nie ma

Pakiet MUST udostępniać trasę stanu z: czasem ostatniego odbioru biegu przez runnera, liczbą biegów w kolejce i w
toku, liczbą biegów dziś wobec sufitu oraz informacją, czy pakiet alertów i źródło świec są podłączone. Runner
niewidziany dłużej niż trzy jego okresy MUST być pokazany jako niepołączony.

#### Scenario: Runner nie pyta od dziesięciu minut

- **WHEN** ostatni odbiór był dziesięć minut temu
- **THEN** stan MUST pokazywać runnera jako niepołączonego wraz z czasem ostatniego odbioru
