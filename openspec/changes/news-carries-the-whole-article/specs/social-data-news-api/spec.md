## MODIFIED Requirements

### Requirement: Stan źródeł wymienia każde zadeklarowane źródło

Kontrakt MUST publikować trasę stanu źródeł newsów, na której każde zadeklarowane i **włączone** źródło
występuje ze swoim rachunkiem opóźnień (`social-data-news-latency`). Dotyczy to także źródła, które jeszcze
nigdy nie zostało pobrane albo nigdy nie odpowiedziało. Źródło wyłączone MUST NOT występować na tej
trasie.

#### Scenario: Źródło, które nigdy nie odpowiedziało

- **WHEN** zadeklarowane źródło od startu procesu przy każdym pobraniu odmawia
- **THEN** trasa stanu MUST je wymienić, z pustym momentem udanego pobrania i powodem ostatniej porażki

#### Scenario: Źródło wyłączone

- **WHEN** źródło jest wyłączone
- **THEN** trasa stanu MUST go nie wymieniać

## ADDED Requirements

### Requirement: Kontrakt nie wydaje newsów źródeł wyłączonych

Lista newsów, także lista zachowanych, MUST obejmować wyłącznie newsy źródeł włączonych. Zawężenie do
źródła wyłączonego MUST dać pustą listę, a nie jego newsy.

#### Scenario: Okno z newsami źródła wyłączonego

- **WHEN** w oknie są newsy źródła włączonego i wyłączonego
- **THEN** odpowiedź MUST zawierać wyłącznie newsy źródła włączonego

### Requirement: News niesie stan i pochodzenie treści

Każdy news w odpowiedzi MUST nieść stan treści i jej pochodzenie (`social-data-news-body`) oraz powód,
gdy treści nie będzie. Pola MUST być obecne zawsze, a brak wartości MUST być wartością pustą.

#### Scenario: News, którego treść jeszcze nie przyszła

- **WHEN** klient odczytuje news, którego treść czeka na dopełnienie
- **THEN** odpowiedź MUST nieść stan „czeka”, pustą treść i lead
