# alerts-alarm Specification

## Purpose
Alarm jako sposób doręczenia pushu reguły alertu: flaga w regule, która zamienia zwykły push w push z alarmem, przebijający
Skupienie i rozpoznawany przez telefon jako budzik.
## Requirements
### Requirement: Reguła może mieć alarm tylko przy pushu

Reguła MUST mieć flagę `alarm`, domyślnie wyłączoną, zapisywaną i zwracaną przez kontrakt pakietu tak jak `push_enabled`.
Zapis reguły z włączonym alarmem i wyłączonym pushem MUST być odmową z powodem, który to nazywa. Reguła zapisana przed tą
zmianą MUST mieć alarm wyłączony. Narzędzia agenta, które piszą regułę, MUST przyjmować tę samą flagę i podlegać tej samej
odmowie.

#### Scenario: Alarm bez pushu

- **WHEN** operator zapisuje regułę z `alarm` włączonym i `push_enabled` wyłączonym
- **THEN** pakiet odmawia zapisu z powodem, że alarm wymaga pushu, i reguła nie powstaje

#### Scenario: Reguła sprzed zmiany

- **WHEN** po wdrożeniu odczytana zostaje reguła zapisana wcześniej
- **THEN** ma `alarm` wyłączony i doręcza zwykły push jak dotąd

### Requirement: Push z alarmem ma własny kształt

Push odpalenia reguły z alarmem MUST mieć poziom przerwania „time-sensitive”, dźwięk alarmu aplikacji zamiast domyślnego,
flagę pozwalającą rozszerzeniu powiadomień go zmienić oraz znacznik alarmu z identyfikatorem odpalenia. Tytuł, treść i link
MUST być takie same jak w zwykłym pushu tej reguły. Push reguły bez alarmu MUST pozostać bez zmian. Push z alarmem MUST
podlegać temu samemu sufitowi wysyłek, ponawianiu i zapisowi wyniku co zwykły push.

#### Scenario: Odpalenie reguły z alarmem

- **WHEN** reguła z pushem i alarmem odpala
- **THEN** każde aktywne urządzenie dostaje push time-sensitive z dźwiękiem alarmu i znacznikiem z identyfikatorem tego
  odpalenia, a wynik jest zapisany przy odpaleniu jak dla zwykłego pushu

#### Scenario: Zwykła reguła po wdrożeniu

- **WHEN** reguła z pushem bez alarmu odpala
- **THEN** push ma dźwięk domyślny, bez poziomu time-sensitive i bez znacznika alarmu

