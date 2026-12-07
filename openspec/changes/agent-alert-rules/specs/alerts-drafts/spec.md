## ADDED Requirements

### Requirement: Zdanie o cenie względem wskaźnika daje regułę z formułą

Gdy katalog ogłasza narzędzie wartości formuły (`strategies-tools`), model szkicu MUST znać język formuł na tyle, żeby
zdanie o cenie względem wskaźnika, o odległości w punktach, procentach albo ATR, o przecięciu albo o dwóch wskaźnikach
zamienić na regułę czytającą wartość formuły. Szkic MUST przejść walidację zapisu razem z próbą odczytu
(`alerts-rules`), więc formuła, której narzędzie nie przyjmuje, MUST wrócić jako wada szkicu. Gdy pakiet strategii nie jest
zamontowany, takie zdanie MUST dać szkic z wadą mówiącą, że formuły są niedostępne, zamiast reguły na innym narzędziu.

#### Scenario: Odległość od EMA

- **WHEN** operator pisze „daj znać, gdy US100 na H1 zbliży się na 20 pkt do EMA 12”
- **THEN** szkic MUST być regułą wartości formuły dla US100 na `HOUR`, porównującą odległość ceny od EMA 12 z progiem 20
  tak, żeby reguła odpaliła przy wejściu w tę odległość z którejkolwiek strony

#### Scenario: Przecięcie dwóch średnich

- **WHEN** operator pisze „powiadom mnie, gdy EMA 12 przetnie EMA 26 w górę na M15 na EURUSD”
- **THEN** szkic MUST być regułą wartości formuły dla EURUSD na `MINUTE_15`, która odpala przy przecięciu w górę
