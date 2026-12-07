## MODIFIED Requirements

### Requirement: Obliczenie obejmuje wyłącznie świece zamknięte

Obliczenie MUST domyślnie pomijać okres, który jeszcze się nie zamknął. Świeca w budowie zmienia się z każdym
kwotowaniem i zaniża własny zakres, więc wskaźnik z niej policzony byłby wartością, która sama się
cofa.

Żądanie MAY wprost poprosić o dołączenie świecy w budowie. Archiwum MUST wtedy dołożyć ją jako ostatni punkt osi, gdy ją
ma i należy ona do żądanego zakresu, i MUST powiedzieć w odpowiedzi, że ostatni punkt jest świecą w budowie. Gdy świecy
w budowie nie ma, odpowiedź MUST być taka jak bez tej prośby i MUST mówić, że świecy w budowie nie dołożono. Świeca
w budowie MUST NOT być zapisywana ani zostawać w żadnej pamięci podręcznej obliczeń.

#### Scenario: Bieżący okres

- **WHEN** żądany zakres sięga chwili obecnej, a bieżący okres jeszcze trwa
- **THEN** ostatnia zwrócona wartość dotyczy ostatniego zamkniętego okresu

#### Scenario: Prośba o świecę w budowie

- **WHEN** żądanie z prośbą o świecę w budowie liczy EMA 12 na `HOUR` o 10:20 UTC w czasie handlu
- **THEN** ostatni punkt osi MUST być świecą 10:00 UTC, a ostatnia wartość EMA MUST być policzona z jej bieżącego zamknięcia
- **AND** odpowiedź MUST mówić, że ostatni punkt jest świecą w budowie
