## Purpose

Reguły alertów na telefonie: operator zakłada, zmienia i usuwa regułę w zakładce Sygnały, z tego samego katalogu
i przez ten sam kontrakt co terminal, i wybiera, czy reguła mówi pushem, Telegramem, czy obydwoma.

## ADDED Requirements

### Requirement: Telefon tworzy, zmienia i usuwa regułę przez kontrakt pakietu

Zakładka Sygnały → Alerty MUST mieć „Nowa reguła”, a każda reguła na liście MUST otwierać swój arkusz z edycją,
historią i usunięciem. Zapis MUST iść przez `POST /alerts/rules` albo `PUT /alerts/rules/{id}`, usunięcie przez
`DELETE` po potwierdzeniu. Odmowa zapisu MUST zostać pokazana w arkuszu, każdy powód przy polu, którego dotyczy, a arkusz
MUST pozostać otwarty z tym, co operator wpisał. Bez sieci zapis i usunięcie MUST być zablokowane z komunikatem.

#### Scenario: Reguła z telefonu

- **WHEN** operator zakłada regułę „US100 poniżej 20000” i zapisuje
- **THEN** pakiet dostaje regułę przez `POST /alerts/rules`, a lista reguł na telefonie i w terminalu ją pokazuje

#### Scenario: Odmowa przy polu

- **WHEN** pakiet odmawia zapisu, bo interwał jest krótszy niż dozwolony
- **THEN** arkusz pokazuje powód przy polu interwału i nic nie zostaje zapisane

### Requirement: Formularz powstaje z katalogu

Formularz MUST powstawać z `GET /alerts/catalog`: źródło (wartość albo zdarzenie), narzędzie, pole wyniku, porównanie,
instrument, typ zdarzenia, atrybut filtra i adresat Telegrama MUST być wyborem z katalogu, a nie polem tekstowym. Argument
`symbol` MUST być wyborem spośród instrumentów, które archiwum śledzi, a wartość atrybutu z wartościami widzianymi MUST
dać się wybrać spośród nich. Wpisywane są nazwa, liczby, wartość filtra spoza widzianych i szablon. Szablon MUST mieć
podgląd i listę pól, które może wypełnić.

#### Scenario: Instrument z listy

- **WHEN** operator wybiera narzędzie z argumentem `symbol`
- **THEN** formularz pokazuje instrumenty śledzone przez archiwum do wyboru

### Requirement: Kanały reguły na telefonie

Nowa reguła z telefonu MUST mieć domyślnie włączony push i brak adresata Telegrama. Operator MUST móc dodać adresata
Telegrama (i bota, gdy adresat ma kilka), zostawić oba kanały albo wyłączyć push przy wybranym adresacie. Formularz
MUST NOT pozwolić zapisać reguły bez kanału. Gdy katalog mówi, że push jest wyłączony albo nie ma żadnego
zarejestrowanego urządzenia, formularz MUST to powiedzieć przy przełączniku pushu.

#### Scenario: Push bez urządzenia

- **WHEN** katalog mówi, że zarejestrowanych urządzeń jest zero
- **THEN** przy przełączniku pushu widać, że push nie ma dokąd dojść

### Requirement: Zdanie wypełnia formularz na telefonie

Gdy katalog mówi, że szkice są dostępne, arkusz MUST mieć pole na zdanie. Szkic MUST wypełnić formularz propozycją
z tym, jak zdanie zostało zrozumiane, z uwagami i z wadami przy polach; MUST NOT niczego zapisać. Prośba MUST nieść stan
przełącznika pushu, a przy edycji — identyfikator reguły.

#### Scenario: Zdanie bez zapisu

- **WHEN** operator wpisuje zdanie i prosi o szkic
- **THEN** formularz jest wypełniony propozycją, a lista reguł pozostaje bez zmian do zapisu

### Requirement: Arkusz reguły pokazuje jej historię

Arkusz istniejącej reguły MUST pokazywać ostatnie odpalenia z wynikiem Telegrama i pushu osobno oraz ostatnie
sprawdzenia, które nie odczytały wartości albo trafiły w czas martwy, z powodami.

#### Scenario: Alert nie przyszedł

- **WHEN** operator otwiera regułę, której ostatni push skończył się „brak APNs”
- **THEN** arkusz pokazuje to odpalenie z powodem pushu
