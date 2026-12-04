## Purpose

Aplikacja iOS operatora: co pokazuje na telefonie, czego świadomie nie pokazuje, jak zachowuje się w tle i bez sieci
oraz jak wygląda. Jest konsumentem kontraktów jak terminal i pocket, a nie ich wydawcą.

## ADDED Requirements

### Requirement: Aplikacja jest konsumentem i niczego nie publikuje

Moduł iOS MUST sięgać do systemu wyłącznie przez opublikowane kontrakty REST, strumienie i WebSocket workbencha
oraz obu gatewayów, z tokenem zalogowanej osoby. MUST NOT mieć własnej bazy, tożsamości usługi ani klucza
współdzielonego, MUST NOT wołać modelu językowego i MUST NOT łączyć się z żadnym `/mcp`. Typy odpowiedzi MUST
pochodzić z kopii kontraktów generowanych z tych samych modeli co terminal. Nieaktualna kopia MUST zatrzymać CI.

#### Scenario: Kontrakt workbencha się zmienia

- **WHEN** model odpowiedzi pakietu workbencha zmienia się, a kopia kontraktu iOS nie jest zregenerowana
- **THEN** sprawdzenie kontraktu modułu iOS w CI kończy się błędem

#### Scenario: Aplikacja nie zna klucza

- **WHEN** przeszukuje się paczkę aplikacji i jej konfigurację budowania
- **THEN** nie ma w nich klucza bramy, klucza OpenAI ani żadnego innego sekretu usługi

### Requirement: Pięć zakładek i zakres ekranów

Aplikacja MUST mieć pięć zakładek: Rynek (wykres i lista instrumentów), Konto, Agent, Sygnały (alerty, strategie,
zespoły) i Archiwa (Polymarket, News, Social). MUST NOT oferować edycji zespołu ani harmonogramów, edycji dokumentu
strategii, edycji reguł alertów poza ich włączaniem i wyłączaniem, siatki wielu wykresów, konfiguracji Telegrama,
ustawień agenta ani zarządzania użytkownikami. Sygnały strategii i wyniki backtestów MUST być tylko do odczytu.
Monitor zespołów MAY pozwolić uruchomić zespół ręcznie, tak jak terminal.

#### Scenario: Operator szuka edytora strategii

- **WHEN** operator otwiera strategię w zakładce Sygnały
- **THEN** widzi krzywą kapitału, statystyki i ostatnie sygnały, bez możliwości zmiany dokumentu

#### Scenario: Reguła alertu wyłączona z telefonu

- **WHEN** operator przełącza regułę w zakładce Sygnały
- **THEN** reguła zostaje wyłączona po stronie pakietu alertów, a jej warunki i odbiorcy pozostają bez zmian

### Requirement: Rola decyduje o tym, co widać

Aplikacja MUST po zalogowaniu zapytać workbench o role (`GET /me`). `viewer` MUST widzieć wyłącznie Archiwa, bez
akcji zapisu. Zakładek Rynek, Konto, Agent i Sygnały `viewer` MUST NOT widzieć. `admin` widzi wszystko. Ukrycie jest
wygodą: obroną pozostaje bramka serwera.

#### Scenario: Viewer otwiera aplikację

- **WHEN** zalogowany `viewer` otwiera aplikację
- **THEN** pasek zakładek ma tylko Archiwa, a karty nie mają akcji edycji

### Requirement: Czat z agentem na telefonie

Zakładka Agent MUST prowadzić rozmowę z workbenchem przez ten sam kontrakt co terminal: wysłanie tury, strumień
odpowiedzi, wywołania narzędzi jako zwijane wiersze, lista sesji. Przerwany strumień MUST zostać dokończony odczytem
transkrypcji po powrocie aplikacji na pierwszy plan, a nie porzucony. Odpowiedź, która ustawiła wykres, MUST mieć akcję
„Pokaż na wykresie”, otwierającą zakładkę Rynek z tym ustawieniem.

#### Scenario: Telefon zablokowany w trakcie odpowiedzi

- **WHEN** operator blokuje telefon w trakcie strumienia i wraca po minucie
- **THEN** aplikacja pokazuje pełną odpowiedź agenta z transkrypcji, bez ponownego wysłania pytania

### Requirement: Tło i brak sieci są stanami nazwanymi

Gdy aplikacja przechodzi w tło, MUST zamknąć gniazda i wstrzymać odpytywanie. Po powrocie na pierwszy plan MUST
odczytać dane od nowa. Bez sieci MUST pokazać ostatnio odczytane dane z czasem ich odczytu i MUST zablokować każdy
zapis z komunikatem. Ekran MUST NOT udawać, że dane są aktualne. Niedostępne źródło MUST być odróżnione od wygasłej
sesji, która prowadzi do ponownego logowania.

#### Scenario: Powrót z tła

- **WHEN** aplikacja była w tle dziesięć minut i wraca na pierwszy plan
- **THEN** wykres, konto i sygnały są odczytane od nowa, zanim pokażą wartości jako bieżące

#### Scenario: Samolot

- **WHEN** operator otwiera Konto bez sieci
- **THEN** widzi ostatnie pozycje z godziną odczytu, a „zamknij wszystko” jest zablokowane z powodem

### Requirement: Wygląd D·Tytan

Aplikacja MUST mieć wyłącznie ciemny motyw D·Tytan: ciepła ciemna szarość (tło `#14120F`), niebieski akcent
(`#4DA3FF`). Świece wzrostowe i zyski MUST być zielone, spadkowe i straty czerwone. Konto live MUST być oznaczone
kolorem i tekstem, nie samym kolorem. Każdy element dotykowy MUST mieć co najmniej 44×44 pt, tekst MUST mieć kontrast
co najmniej 4,5:1, a interfejs MUST mówić po polsku i obsługiwać Dynamic Type.

#### Scenario: Kontrast tokenów

- **WHEN** test sprawdza pary tekst–tło z tokenów motywu
- **THEN** każda para ma kontrast co najmniej 4,5:1

### Requirement: Dystrybucja przez TestFlight i build lokalny

Aplikacja MUST być budowana lokalnie na Macu operatora i dystrybuowana przez TestFlight. MUST NOT korzystać
z chmurowego budowania ani z aktualizacji kodu bez nowego buildu. Adres workbencha i gatewayów MUST być
konfiguracją budowania, a nie wartością wpisaną w kod.

#### Scenario: Build na produkcję

- **WHEN** operator buduje archiwum dla TestFlight
- **THEN** aplikacja łączy się z adresami produkcyjnymi z konfiguracji budowania, bez żadnej usługi pośredniej
