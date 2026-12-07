## ADDED Requirements

### Requirement: Szkic zna przełącznik pushu formularza

Prośba o szkic MUST móc nieść stan przełącznika pushu z formularza. Szkic MUST mieć push w tym stanie, a przy zmianie
reguły — push tej reguły, chyba że prośba go włącza. Zdanie, które nie nazywa adresata, przy włączonym pushu MUST dać
regułę bez adresata Telegrama, a nie wadę „nikogo nie powiadamia”; model MUST NOT wybierać kanału.

#### Scenario: Szkic z telefonu

- **WHEN** operator pisze na telefonie „US100 poniżej 20000, raz” z włączonym pushem i bez nazwy adresata
- **THEN** szkic MUST mieć włączony push, brak adresata i nie mieć wady przy polu adresata
