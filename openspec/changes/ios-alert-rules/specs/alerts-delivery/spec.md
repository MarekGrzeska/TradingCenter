## ADDED Requirements

### Requirement: Reguła tylko z pushem jest doręczana pushem

Odpalenie reguły bez adresata Telegrama MUST zostać wysłane wyłącznie pushem, a jego stan MUST iść za wynikiem pushu:
push doręczony choć na jedno urządzenie to odpalenie doręczone; push nieudany, bez skonfigurowanego APNs albo bez
zarejestrowanego urządzenia to odpalenie niedoręczalne z powodem pushu; odpowiedź przejściowa APNs MUST być ponawiana
w oknie ponowień pakietu. Reguła jednorazowa MUST wyłączyć się po doręczonym pushu i MUST wrócić, gdy push nie dotarł.

#### Scenario: Reguła tylko z pushem odpala

- **WHEN** reguła bez adresata Telegrama odpala, a APNs przyjmuje push
- **THEN** odpalenie MUST być doręczone, a brama Telegrama MUST NOT zostać zapytana

#### Scenario: Reguła tylko z pushem bez kluczy APNs

- **WHEN** reguła bez adresata Telegrama odpala w procesie bez ustawień APNs
- **THEN** odpalenie MUST być niedoręczalne z powodem „brak APNs”

## MODIFIED Requirements

### Requirement: Reguła ma sufit wysyłek na godzinę

Reguła MUST NOT doręczyć więcej wiadomości w ciągu godziny niż sufit z ustawień pakietu, jakimkolwiek kanałem mówi.
Odpalenia ponad sufit MUST być zapisane jako zdławione i MUST NOT być wysyłane później. Pierwsze zdławienie w danej
godzinie MUST dać jedną wiadomość mówiącą, że reguła została zdławiona i ile odpaleń pominięto do tej chwili: do
adresata reguły, a reguła bez adresata Telegrama — pushem.

Reguła „każdy post” ustawiona przez pomyłkę na archiwum, które właśnie nadrabia zaległości, to setki
wiadomości. Jedna wiadomość o zdławieniu mówi więcej niż one wszystkie.

#### Scenario: Zalew zdarzeń

- **WHEN** reguła pasuje do stu zdarzeń w ciągu minuty, a sufit to dziesięć na godzinę
- **THEN** MUST zostać doręczone dziesięć wiadomości i jedna wiadomość o zdławieniu

#### Scenario: Zalew reguły tylko z pushem

- **WHEN** reguła bez adresata Telegrama przekracza sufit
- **THEN** kolejne odpalenia MUST być zdławione, a wiadomość o zdławieniu MUST pójść jednym pushem

### Requirement: Brak bramy jest stanem wspieranym

Gdy brama Telegrama nie jest zamontowana w procesie, pakiet MUST przyjmować zdarzenia, sprawdzać
warunki i zapisywać odpalenia reguł z adresatem Telegrama jako niedoręczalne z powodem „brak bramy”. Reguła bez
adresata Telegrama MUST być doręczana pushem jak zawsze. Pakiet MUST NOT odmawiać startu i MUST powiedzieć w trasie
stanu, że nie doręcza przez Telegram.

#### Scenario: Proces bez bramy

- **WHEN** reguła odpala w procesie bez bramy Telegrama
- **THEN** odpalenie MUST zostać zapisane z powodem „brak bramy”, a trasa stanu MUST mówić, że pakiet nie doręcza
