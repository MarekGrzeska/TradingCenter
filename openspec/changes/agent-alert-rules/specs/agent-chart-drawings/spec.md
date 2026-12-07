## ADDED Requirements

### Requirement: Rysunek daje regule alertu odległość ceny

Moduł MUST publikować katalogowi, z którego czytają reguły alertów, narzędzie tylko do odczytu
`drawing_distance(symbol, drawing_id)`. Narzędzie MUST zwracać bieżącą cenę instrumentu (świecę w budowie, a przy
zamkniętym rynku ostatnią zamkniętą, z informacją, która to), cenę rysunku w tej chwili i odległość ceny od rysunku jako
liczby, które reguła wartości porównuje z progiem:

- `distance`: cena minus cena rysunku. Dla strefy MUST być 0 wewnątrz pasma, cena minus górna krawędź nad nim i cena
  minus dolna krawędź pod nim;
- `abs_distance`: wartość bezwzględna `distance`;
- `distance_pct`: `distance` w procentach bieżącej ceny;
- `above` i `below`: 1, gdy cena jest nad rysunkiem albo pod nim, w przeciwnym razie 0;
- `inside`: dla strefy 1 wewnątrz pasma, a 0 poza nim; dla poziomu i linii trendu wartość pusta.

Ceną poziomu MUST być jego cena. Ceną linii trendu MUST być cena prostej przez jej dwa punkty w chwili odczytu, także
poza odcinkiem między punktami. Granice rysunku w czasie MUST NOT zmieniać odczytu: strefa ograniczona w czasie jest
mierzona swoimi cenami. Rysunek zgaszony MUST być mierzony tak samo jak zapalony.

Narzędzie MUST odmówić z powodem, gdy rysunku o tym identyfikatorze nie ma albo należy do innego instrumentu, oraz gdy
archiwum nie ma dla instrumentu żadnej ceny. Narzędzie MUST NOT niczego zmieniać.

#### Scenario: Odległość od poziomu

- **WHEN** na US100 stoi poziom 21 500, a cena bieżąca to 21 480
- **THEN** `distance` MUST wynosić -20, `abs_distance` 20, a `below` 1

#### Scenario: Cena w strefie

- **WHEN** na US100 stoi strefa 21 400–21 450, a cena bieżąca to 21 420
- **THEN** `inside` MUST wynosić 1, a `distance` 0

#### Scenario: Linia trendu za swoim drugim punktem

- **WHEN** linia trendu biegnie od 21 000 w poniedziałek o 10:00 do 21 100 we wtorek o 10:00, a odczyt jest w środę
  o 10:00
- **THEN** cena rysunku MUST wynosić 21 200

#### Scenario: Rysunek usunięty albo z innego instrumentu

- **WHEN** reguła czyta `drawing_distance` dla US100 i rysunku, którego nie ma albo który stoi na EURUSD
- **THEN** narzędzie MUST odmówić z powodem, więc zapis takiej reguły MUST zostać odrzucony

#### Scenario: Przebicie poziomu w górę

- **WHEN** reguła porównuje `above` z progiem 0 przez `gt`, a cena przechodzi z 21 490 na 21 510 przy poziomie 21 500
- **THEN** reguła MUST odpalić na tym przejściu i MUST NOT odpalać ponownie, dopóki cena zostaje nad poziomem
