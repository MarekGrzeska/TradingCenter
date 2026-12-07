## MODIFIED Requirements

### Requirement: Inny interwał i inny instrument

Operator `@` MUST liczyć swój lewy operand w kontekście innego interwału (prawy operand jest nazwą
rozdzielczości archiwum: `MINUTE` … `WEEK`) albo innego instrumentu (każda inna nazwa albo stała tekstowa).
Oba konteksty MAY się łączyć (`close @ US500 @ DAY`). Wynik MUST być dopasowany do osi, na której stoi
wyrażenie: w chwili decyzji *t* MUST obowiązywać ostatni punkt tamtej serii, który był dostępny najpóźniej w *t*.
W backteście i w sygnale strategii świeca jeszcze się formująca MUST NOT być widoczna. Jedynym wyjątkiem jest wartość
formuły na żywo (`strategies-tools`, „Wartość formuły z ceny bieżącej”): tam każdy kontekst MUST kończyć się swoją
świecą w budowie, gdy archiwum ją ma. `stale(x)` MUST zwracać prawdę, gdy ostatni dostępny punkt
`x` jest starszy niż jeden okres jego rozdzielczości.

#### Scenario: Wyższy interwał w środku jego świecy

- **WHEN** strategia na `HOUR` liczy `close @ HOUR_4` na świecy kończącej się o 10:00 UTC
- **THEN** wartość MUST pochodzić ze świecy H4 zamkniętej o 08:00 UTC, nie z tej, która trwa

#### Scenario: Rynek drugiego instrumentu zamknięty

- **WHEN** strategia na BTCUSD liczy `close @ US100` w sobotę
- **THEN** wartość MUST być zamknięciem ostatniej świecy US100 sprzed zamknięcia rynku
- **AND** `stale(close @ US100)` MUST być prawdą

#### Scenario: Wyższy interwał w wartości na żywo

- **WHEN** wartość na żywo na `MINUTE_5` liczy `close - ema(20) @ HOUR_4` o 10:20 UTC
- **THEN** EMA 20 z H4 MUST obejmować świecę H4 trwającą od 08:00 UTC
