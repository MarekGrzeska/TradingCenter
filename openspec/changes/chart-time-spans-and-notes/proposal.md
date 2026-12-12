## Why

Na wykresie da się dziś zaznaczyć tylko cenę: poziom, strefę między dwiema cenami albo linię trendu. Nie da się
zaznaczyć **czasu**, czyli dnia decyzji FOMC, godziny odczytu CPI albo tygodnia wyników. Obejście w postaci strefy
od 0 do miliona psuje odczyt, edytor i reguły alertów. Rysunek nie potrafi też nic powiedzieć o sobie poza krótką
etykietą, więc to, *dlaczego* linia stoi akurat tam (np. „odczyt 3,1% r/r przy konsensusie 2,9%”), żyje tylko w
starej rozmowie z agentem.

## What Changes

- Nowy, czwarty kształt rysunku: **pas czasowy** (`span`). To okno od chwili do chwili na całej wysokości wykresu,
  bez ceny. Pas bez końca jest pionową linią w jednej chwili, np. o 14:30 przy publikacji CPI.
- Każdy rysunek, poziomy i pionowy, MAY nieść **notatkę**: dłuższy tekst w tym samym podzbiorze Markdownu, którego
  używa agent w rozmowie. Etykieta zostaje krótkim podpisem na wykresie, a notatka jest treścią do przeczytania.
- Agent stawia pasy i notatki narzędziem `draw_on_chart` i dopisuje lub zmienia notatkę istniejącego rysunku bez
  kasowania go. `list_chart_drawings` zwraca notatki.
- Terminal rysuje pasy i oznacza rysunki z notatką. Kliknięcie rysunku z notatką otwiera **modal** z jego opisem,
  notatką oraz działaniami, które dziś daje karta przy obiekcie. Rysunek bez notatki dalej otwiera kartę, a w niej
  pojawia się „Dodaj notatkę”.
- Operator poprawia ręcznie początek i koniec pasa oraz notatkę dowolnego rysunku. Robi to przez kartę, modal,
  listę obiektów i arkusz w aplikacji iOS.
- Aplikacja iOS rysuje pasy i pokazuje notatkę w arkuszu rysunku.
- `drawing_distance` (reguły alertów na rysunku) odmawia pasa czasowego, bo pas nie ma ceny.
- Zmiana kontraktu `agent/contract.py`. Konsumenci, którzy jeszcze go nie obsługują, pomijają kształt `span`
  zamiast się wywracać, tak jak dziś robi aplikacja iOS. Pole `note` jest dodatkiem.

## Capabilities

### New Capabilities

Brak.

### Modified Capabilities

- `agent-chart-drawings`: czwarty kształt (pas czasowy), notatka przy rysunku, notatka w narzędziach agenta i w
  ręcznej poprawce, odmowy dla pasa i dla zbyt długiej notatki.
- `terminal-chart`: rysowanie pasa, znak notatki na rysunku, notatka i czas pasa na liście obiektów.
- `terminal-chart-objects`: wskazywanie pasa (obiekt z ceną wygrywa z pasem pod kursorem) oraz modal z notatką.
- `ios-chart` (wciąż w niezarchiwizowanej zmianie `ios-app`): pas na wykresie telefonu i notatka w arkuszu,
  dodane jako nowy wymóg.

## Impact

- `modules/workbench/agent`: `models.py`, `contract.py` (`ChartSpanOut`, `note`, `PatchDrawingIn`),
  `store/drawings.py`, `tools/drawings.py`, `tools/drawing_distance.py`, `routers/drawings.py`. Migracja łańcucha
  `agent` dodaje `kind = 'span'`, `note`, `price_a` dopuszczające NULL dla pasa i nowe więzy. Nowa rewizja promptu
  opisuje cztery kształty i notatkę.
- `packages/tc-chart`: nowa klasa `SpanPrimitive`.
- `modules/terminal`: `useDrawingLayers`, `DrawingCard`, `DrawingEditor`, `DrawingList`, `drawingFields`, nowy
  `DrawingNoteDialog` na `ModalShell`.
- `modules/ios`: `chart-island` (pas), `drawings.ts`, `Sheets.tsx`.
- Wygenerowane kontrakty terminala, pocketa i iOS (skill `contract-sync`).
- Narzędzie Claude Code `/chart-tools/mcp` dostaje to samo bez osobnej pracy, bo podaje ten sam `draw_on_chart`.
- `review.md` powstanie po wdrożeniu, jak przy każdej zmianie w tym repozytorium.
