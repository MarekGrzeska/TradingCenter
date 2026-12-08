## ADDED Requirements

### Requirement: Bieg jest zapisem jednego wykonania, od zgłoszenia do końca

Bieg MUST nieść: automatyzację, wejście, źródło uruchomienia (`operator`, `schedule`, `alert` z identyfikatorem
odpalenia), stan, czasy zgłoszenia, odbioru i końca, nazwę i numer rewizji skilla, z którą ruszył, powód zakończenia,
streszczenie wyniku oraz artefakty, które zapisał. Stan MUST być jednym z: `queued`, `running`, `completed`, `failed`,
`cancelled`, `expired`. Bieg zakończony MUST NOT zmieniać stanu.

#### Scenario: Bieg zakończony powodzeniem

- **WHEN** runner zgłasza koniec biegu z powodzeniem i streszczeniem
- **THEN** bieg MUST mieć stan `completed`, czas końca i streszczenie, a jego artefakty MUST być z nim powiązane

#### Scenario: Zgłoszenie końca biegu już zakończonego

- **WHEN** koniec jest zgłaszany dla biegu w stanie `failed`
- **THEN** zgłoszenie MUST zostać odrzucone, a stan MUST pozostać `failed`

### Requirement: To samo źródło daje jeden bieg

Uruchomienie MUST nieść klucz źródła. Dwa uruchomienia z tym samym kluczem MUST dać jeden bieg, a drugie MUST
odpowiedzieć istniejącym. Uruchomienie ręczne MUST dostawać klucz własny, niepowtarzalny.

#### Scenario: Pakiet alertów ponawia zgłoszenie

- **WHEN** to samo odpalenie reguły zgłasza uruchomienie drugi raz
- **THEN** MUST istnieć jeden bieg, a odpowiedź MUST wskazać jego identyfikator

### Requirement: Bieg jest odbierany najwyżej raz

Odbiór MUST oddawać najwyżej jeden bieg, najstarszy w kolejce, i MUST oznaczać go jako `running` w tej samej operacji,
która go odczytuje. Bieg odebrany MUST NOT zostać oddany ponownie. Odbiór MUST nieść wszystko, czego wykonanie
potrzebuje: wejście, treść i pliki rewizji skilla, listę narzędzi i limit czasu. Odbiór MUST być przyjmowany wyłącznie
od aplikacji runnera.

#### Scenario: Dwa odbiory naraz

- **WHEN** dwa wywołania odbioru trafiają na kolejkę z jednym biegiem
- **THEN** dokładnie jedno MUST dostać bieg, a drugie MUST dostać pustą odpowiedź

#### Scenario: Odbiór przez inną aplikację

- **WHEN** odbiór woła aplikacja spoza listy runnera
- **THEN** wywołanie MUST zostać odrzucone, a kolejka MUST pozostać bez zmian

### Requirement: Bieg, który nie ruszył albo nie wrócił, kończy się sam

Bieg w stanie `queued` dłużej niż najdłuższe dopuszczalne opóźnienie swojej automatyzacji MUST przejść w `expired`.
Bieg w stanie `running` dłużej niż limit czasu automatyzacji powiększony o zapas MUST przejść w `failed` z powodem
`lost`. Bieg zgubiony MUST NOT być uruchamiany ponownie.

#### Scenario: Runner nie odbiera

- **WHEN** bieg czeka w kolejce 121 minut przy dopuszczalnym opóźnieniu 120
- **THEN** bieg MUST mieć stan `expired` i MUST NOT zostać oddany przy następnym odbiorze

#### Scenario: Kontener agenta zrestartowany w trakcie biegu

- **WHEN** bieg jest `running`, a jego koniec nie został zgłoszony przed upływem limitu i zapasu
- **THEN** bieg MUST mieć stan `failed` z powodem `lost`

### Requirement: Dzienny sufit biegów

Pakiet MUST odmawiać utworzenia biegu, gdy liczba biegów utworzonych danego dnia w czasie operatora osiągnęła
skonfigurowany sufit. Odmowa MUST nieść powód nazywający sufit. Uruchomienie ręczne przez operatora MUST podlegać temu
samemu sufitowi.

#### Scenario: Sufit osiągnięty

- **WHEN** dziś powstało już tyle biegów, ile wynosi sufit, a reguła zgłasza kolejne uruchomienie
- **THEN** bieg MUST NOT powstać, a odpowiedź MUST nieść powód „sufit dzienny”

### Requirement: Operator może przerwać bieg w kolejce

Operator MUST móc anulować bieg w stanie `queued`; bieg MUST przejść w `cancelled`. Anulowanie biegu `running` MUST
oznaczyć go jako `cancelled` i MUST NOT obiecywać przerwania procesu po stronie agenta.

#### Scenario: Anulowanie przed odbiorem

- **WHEN** operator anuluje bieg czekający w kolejce
- **THEN** bieg MUST mieć stan `cancelled` i MUST NOT zostać oddany przy odbiorze

### Requirement: Koniec biegu jest zdarzeniem dla alertów

Pakiet MUST ogłosić pakietowi alertów typ zdarzenia `automations.run.finished` ze schematem atrybutów: `automation`,
`run_id`, `status`, `reason`, `started_by`, `artifact_id`, `artifact_title`. Każdy bieg, który osiągnął stan końcowy,
MUST zostać opublikowany raz; znacznik publikacji MUST być stawiany dopiero po przyjęciu zdarzenia, tak że odmowa albo
brak odpowiedzi zostawia bieg do ponowienia. Gotowa treść zdarzenia MUST nazywać automatyzację, wynik i powód, a gdy
bieg zapisał artefakt — nieść link do niego w terminalu i w aplikacji iOS. Brak pakietu alertów MUST być działającą
konfiguracją: biegi kończą się bez publikacji.

#### Scenario: Bieg zapisał artefakt

- **WHEN** bieg kończy się powodzeniem z jednym artefaktem
- **THEN** zdarzenie MUST nieść `status` = `completed`, identyfikator i tytuł artefaktu oraz link do niego

#### Scenario: Pakiet alertów nie odpowiada

- **WHEN** publikacja zdarzenia nie dostaje odpowiedzi
- **THEN** bieg MUST pozostać nieoznaczony i MUST zostać opublikowany przy następnym wymiataniu

#### Scenario: Bieg wygasł w kolejce

- **WHEN** bieg przechodzi w `expired`
- **THEN** zdarzenie MUST zostać opublikowane ze `status` = `expired` i powodem
