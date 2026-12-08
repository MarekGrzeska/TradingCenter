## ADDED Requirements

### Requirement: News ze źródła oznaczonego do ogłaszania jest zdarzeniem

Wpis źródła newsów MAY nieść oznaczenie, że jego newsy są ogłaszane. Pakiet MUST ogłosić pakietowi alertów typ
zdarzenia `social.news.arrived` ze schematem atrybutów `source`, `publisher`, `author`, `title`, `url` i MUST
publikować jedno zdarzenie na każdy nowy news z oznaczonego źródła. News ze źródła bez oznaczenia MUST NOT być
publikowany. Znacznik publikacji MUST być stawiany dopiero po przyjęciu zdarzenia; odmowa albo brak odpowiedzi MUST
zostawić news do ponowienia w kolejnym przebiegu. News starszy niż okno publikacji MUST NOT być ogłaszany, także przy
pierwszym pobraniu nowego źródła.

#### Scenario: Nowy artykuł w oznaczonym źródle

- **WHEN** kolektor zapisuje nowy news ze źródła oznaczonego do ogłaszania
- **THEN** MUST zostać opublikowane jedno zdarzenie z tytułem, autorem i adresem tego newsa

#### Scenario: Źródło bez oznaczenia

- **WHEN** kolektor zapisuje nowy news ze źródła bez oznaczenia
- **THEN** zdarzenie MUST NOT zostać opublikowane

#### Scenario: Pierwsze pobranie nowego źródła

- **WHEN** źródło oznaczone do ogłaszania jest pobierane pierwszy raz i niesie 20 pozycji z ostatnich godzin
- **THEN** pozycje starsze niż okno publikacji MUST NOT zostać ogłoszone

#### Scenario: Pakiet alertów nieobecny

- **WHEN** pakiet alertów nie jest zamontowany
- **THEN** newsy MUST być zbierane jak dotąd, bez publikacji i bez znaczników
