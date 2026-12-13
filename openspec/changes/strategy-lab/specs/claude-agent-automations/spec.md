## ADDED Requirements

### Requirement: Runner stosuje limit tur z odbioru

Runner MUST uruchamiać proces biegu z limitem tur, który niósł odbiór. Gdy odbiór go nie niesie, runner MUST zastosować
80. Bieg zatrzymany przez limit tur MUST zostać zgłoszony jako nieudany z powodem, który nazywa limit tur.

#### Scenario: Bieg z limitem 300

- **WHEN** odbiór niesie limit tur 300
- **THEN** proces biegu MUST zostać uruchomiony z limitem 300

#### Scenario: Limit wyczerpany

- **WHEN** proces biegu kończy się, bo wyczerpał limit tur
- **THEN** bieg MUST zostać zgłoszony jako nieudany z powodem nazywającym limit tur

### Requirement: Instrukcja biegu odsyła pytania na później

Instrukcja biegu z obrazu MUST mówić, że pytanie do operatora zostawia się wyłącznie narzędziem pytań, z odpowiedzią
domyślną, i że bieg nie czeka na odpowiedź: pracuje dalej według tej odpowiedzi domyślnej. Bieg bez narzędzia pytań w
profilu MUST dalej traktować potrzebę pytania jako przeszkodę kończącą bieg z powodem.

#### Scenario: Bieg ma wątpliwość co do kierunku

- **WHEN** bieg z narzędziem pytań w profilu nie wie, który z dwóch kierunków wybrać
- **THEN** bieg MUST zapisać pytanie z odpowiedzią domyślną, pójść za nią i zakończyć się wynikiem, nie porażką
