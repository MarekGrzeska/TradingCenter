## MODIFIED Requirements

### Requirement: Pięć zakładek i zakres ekranów

Aplikacja MUST mieć pięć zakładek: Rynek (wykres i lista instrumentów), Konto, Agent, Sygnały (alerty, strategie,
zespoły) i Archiwa (Polymarket, News, Social). Reguły alertów MUST dać się w zakładce Sygnały tworzyć, zmieniać,
włączać, wyłączać i usuwać (`ios-alerts`). Aplikacja MUST NOT oferować edycji zespołu ani harmonogramów, edycji dokumentu
strategii, siatki wielu wykresów, konfiguracji Telegrama (adresatów i botów), ustawień agenta ani zarządzania
użytkownikami. Sygnały strategii i wyniki backtestów MUST być tylko do odczytu. Monitor zespołów MAY pozwolić uruchomić
zespół ręcznie, tak jak terminal.

#### Scenario: Operator szuka edytora strategii

- **WHEN** operator otwiera strategię w zakładce Sygnały
- **THEN** widzi krzywą kapitału, statystyki i ostatnie sygnały, bez możliwości zmiany dokumentu

#### Scenario: Reguła alertu wyłączona z telefonu

- **WHEN** operator przełącza regułę w zakładce Sygnały
- **THEN** reguła zostaje wyłączona po stronie pakietu alertów, a jej warunki i odbiorcy pozostają bez zmian
