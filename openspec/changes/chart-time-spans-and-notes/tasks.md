## 1. Zapis (workbench, łańcuch `agent`)

- [x] 1.1 Migracja `0017`: kolumna `note` z `CHECK` długości, `price_a` NULL-able, więzy dla `level`/`zone`/`trendline` wymagające `price_a`, `kind` z `'span'`, `span_shape`; downgrade kasuje pasy przed przywróceniem więzów
- [x] 1.2 Ta sama migracja: rewizja promptu `v13` (cztery kształty, notatka, `annotate`) w obu wariantach
- [x] 1.3 `models.py`: `ChartSpan` (`start`, `end`), `note` na każdym kształcie; `ChartDrawingGeometry` z czterema
- [x] 1.4 `store/drawings.py`: zapis i odczyt pasa i `note`, aktualizacja notatki oraz `start`/`end` przy zachowaniu `id` i `created_at`
- [x] 1.5 Testy `-m db`: więzy odrzucają pas z ceną, pas z końcem nie po początku, notatkę ponad granicę; poprawka notatki zachowuje tożsamość

## 2. Narzędzia agenta

- [x] 2.1 `tools/drawings.py`: schemat i walidacja `span` oraz `note` (bez zwijania nowych linii), pole `annotate`, odmowy z delty spec (konflikt `remove`/`annotate`, nieistniejący id, długość notatki)
- [x] 2.2 `list_chart_drawings` zwraca `start`/`end` pasa i `note` w całości
- [x] 2.3 `tools/drawing_distance.py`: odmowa dla pasa
- [x] 2.4 Testy jednostkowe walidacji i odmów; jeden test, że `annotate` przechodzi przez `/chart-tools/mcp`

## 3. Kontrakt REST

- [x] 3.1 `contract.py`: `ChartSpanOut` w `ChartGeometryOut`, `note` w `ChartDrawingOut`, `note`/`start`/`end` w `PatchDrawingIn` (422 dla `start`/`end` przy innym kształcie)
- [x] 3.2 `routers/drawings.py` przenosi nowe pola; test happy path, jeden błąd, jedna odmowa
- [x] 3.3 Skill `contract-sync`: kontrakty terminala, pocketa i iOS

## 4. `packages/tc-chart`

- [x] 4.1 `SpanPrimitive`: pas na całą wysokość pod serią, linia dla pasa bez końca, minimum jednej świecy, pomijanie pasa spoza wczytanego zakresu, `hitTest` z `zOrder: "bottom"`
- [x] 4.2 Znak notatki w chipie etykiety przez `drawChip` dla wszystkich czterech kształtów
- [x] 4.3 Testy `SpanPrimitive` (geometria, pas węższy niż świeca, pas poza zakresem, hit-test)

## 5. Terminal

- [x] 5.1 `useDrawingLayers` i mapery kontraktu: pas i `note`
- [x] 5.2 `drawingFields.ts` i `DrawingEditor`: pola początku/końca dla pasa; lista pokazuje pas i znak notatki
- [x] 5.3 `DrawingNoteDialog` na `ModalShell`: opis, notatka jako Markdown (renderer z `MessageBody`), edycja i zdjęcie notatki, Edytuj/Zgaś/Usuń; zamknięcie zdejmuje wskazanie
- [x] 5.4 Wskazanie rysunku z notatką otwiera dialog, a bez notatki kartę z „Dodaj notatkę”
- [x] 5.5 Testy: dialog (happy path, nieudany zapis, zamknięcie), poziom wewnątrz pasa wygrywa w trafieniu

## 6. Aplikacja iOS

- [x] 6.1 `drawings.ts` i `bridge.ts`: pas i `note`; `chart-island` rysuje pas przez `SpanPrimitive`
- [x] 6.2 `DrawingSheet`: notatka przez `agent/Markdown.tsx`, edycja notatki, początek/koniec dla pasa
- [x] 6.3 Testy `drawings.test.ts` i arkusza

## 7. Zamknięcie

- [x] 7.1 Aktualizacja README pakietu `agent` (czego dotyczy zapis rysunków) i `packages/tc-chart/README.md`
- [ ] 7.2 Po wdrożeniu: agent stawia pas dnia FOMC z notatką na US100, a operator otwiera go w terminalu i na telefonie (build Release)
- [ ] 7.3 `review.md`
