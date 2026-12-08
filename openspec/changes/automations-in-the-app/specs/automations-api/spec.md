## MODIFIED Requirements

### Requirement: Wołający są sprawdzani przez pakiet, w trzech rolach

Pakiet MUST prowadzić własny rekord wołających, oparty na identyfikatorze aplikacji z tokenu. MUST rozróżniać cztery
role: ekrany operatora (odczyt przez kontrakt REST), działania operatora (usunięcie artefaktu, uruchomienie i anulowanie
biegu przez kontrakt REST — terminal i aplikacja iOS), piszących (zapis skilli, automatyzacji i artefaktów bez biegu,
przez REST i narzędzia) oraz runnera (odbiór i zakończenie biegu, zapis artefaktu z biegu). Rola MUST być sprawdzana po
stronie pakietu przy każdym wywołaniu, niezależnie od ustawień klienta. Uruchomienie zgłaszane przez pakiet alertów
MUST być przyjmowane wyłącznie z wnętrza procesu i MUST być odrzucane, gdy przychodzi z zewnątrz.

#### Scenario: Uruchomienie w imieniu reguły z internetu

- **WHEN** żądanie spoza procesu zgłasza uruchomienie z kluczem źródła odpalenia alertu
- **THEN** żądanie MUST zostać odrzucone, a bieg MUST NOT powstać

#### Scenario: Terminal uruchamia ręcznie

- **WHEN** aplikacja terminala woła uruchomienie biegu na trasie operatora
- **THEN** bieg MUST powstać ze źródłem `operator`

#### Scenario: Aplikacja iOS zapisuje automatyzację

- **WHEN** aplikacja iOS woła zapis automatyzacji przez kontrakt REST
- **THEN** zapis MUST zostać odrzucony, bo działania operatora nie obejmują zapisu

## ADDED Requirements

### Requirement: Rozmowa dostaje osobną powierzchnię narzędzi

Pakiet MUST budować dla rozmowy w tym samym procesie osobny serwer narzędzi, wołany jak funkcja, bez transportu
sieciowego. Jego narzędzia MUST być tymi z wymagań `agent-automations-tools` i żadnymi innymi. Założenie, zmiana,
usunięcie i uruchomienie automatyzacji z tego serwera MUST być przyjmowane bez sprawdzania listy piszących, bo jedynym
wołającym jest rozmowa operatora; serwer MUST NOT być montowany pod żadnym adresem.

#### Scenario: Ten sam serwer z zewnątrz

- **WHEN** żądanie z sieci trafia pod `/automations/mcp`
- **THEN** zapis automatyzacji MUST dalej wymagać roli piszącego
