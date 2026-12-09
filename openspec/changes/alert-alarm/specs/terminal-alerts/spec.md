## ADDED Requirements

### Requirement: Formularz reguły ma przełącznik alarmu

Formularz reguły w terminalu MUST mieć pole „Alarm” obok pushu na iPhone, dostępne tylko przy włączonym pushu; wyłączenie
pushu MUST wyłączyć alarm. Lista reguł MUST pokazywać, że reguła ma alarm. Szkic ze zdania MUST NOT zmieniać stanu pola
alarmu ustawionego przez operatora.

#### Scenario: Reguła z alarmem z terminala

- **WHEN** operator zaznacza push na iPhone i alarm, a potem zapisuje regułę
- **THEN** reguła ma alarm i lista reguł to pokazuje
