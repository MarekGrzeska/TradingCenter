## Context

Rysunki trzyma tabela `chart_drawings` w łańcuchu `agent`. Ma cztery wspólne kolumny geometrii (`time_a`, `price_a`,
`time_b`, `price_b`) i osobny `CHECK` dla każdego `kind`. `price_a` jest dziś `NOT NULL`, a `price_positive`
zakłada, że każdy rysunek ma cenę. Na sufit składa się 100 rysunków na symbol, zgaszone też się liczą. Kształt
czytają cztery miejsca, każde własną gałęzią po `kind`:
- `tools/drawings.py` (schemat narzędzia i walidacja),
- `contract.py` (`ChartGeometryOut`, `PatchDrawingIn`),
- terminal (`drawingFields.ts`, `useDrawingLayers.ts`),
- aplikacja iOS (`drawings.ts`, `chart-island`).

`drawing_distance` z alertów woła rysunek po identyfikatorze. Kliknięcie w wykres terminala rozstrzyga
`hoveredObjectId` biblioteki, czyli `hitTest` prymitywów. Kartę przy obiekcie rysuje `DrawingCard`, a dialogi
terminala wychodzą z `ui/ModalShell.tsx`.

## Goals / Non-Goals

**Goals:**
- Pas czasowy żyje w tym samym zapisie, ma te same identyfikatory, sufit i narzędzia co pozostałe kształty, więc
  gaszenie, lista i ręczna poprawka działają bez nowej drogi.
- Notatkę może pisać i czytać zarówno model, jak i operator, bez kasowania rysunku.

**Non-Goals:**
- **Warstwa kalendarza wspólna dla wszystkich instrumentów.** FOMC dotyczy US100 i EURUSD naraz, a pas należy do
  jednego instrumentu. Agent stawia go na każdym symbolu, o który prosi operator. Wspólny kalendarz wydarzeń byłby
  osobnym bytem z własnym źródłem dat i jest osobną zmianą.
- Pas powtarzany codziennie, np. sesja albo „kill zone”.
- Rysowanie myszą w terminalu. Rysunki dalej stawia agent albo Claude Code, a operator je poprawia.
- Zdejmowanie końca pasa ręczną poprawką, czyli zamiana okna na chwilę. Robi to agent przez skasowanie i postawienie
  na nowo.

## Decisions

**1. Pas jako czwarty `kind` w `chart_drawings`, nie osobna tabela.** `time_a` przechowuje początek, `time_b`
koniec albo NULL, a `price_a` i `price_b` mają NULL. Migracja zdejmuje `NOT NULL` z `price_a` i przepisuje więzy
tak, żeby `level`, `zone` i `trendline` dalej wymagały `price_a`. Dochodzi `span_shape`:
`time_a NOT NULL AND price_a IS NULL AND price_b IS NULL AND (time_b IS NULL OR time_b > time_a)`.
Odrzucone alternatywy:
- osobna tabela pasów: druga lista, drugi sufit i drugie identyfikatory, a gaszenie i lista musiałyby czytać dwie
  tabele;
- cena-wartownik `price_a = 0`: łamie `price_positive` i kłamie w każdym miejscu, które czyta cenę.

**2. Notatka to jedna kolumna `note text NULL`, Markdown, `CHECK (char_length(note) <= 4000)`, a nie JSONB z
parami klucz–wartość.** Notatkę czytają człowiek i model, nikt jej nie odpytuje SQL-em. Para „Odczyt: 3,1%” zapisuje
się w Markdownie jako `**Odczyt:** 3,1%`, bez schematu, którego nikt nie pilnuje. Pusty tekst zapisuje się jako
NULL. W przeciwieństwie do etykiety nowe linie zostają, bo `_as_text` zwija białe znaki, a notatka potrzebuje
akapitów. Odrzucone: JSONB `metadata`, bo strukturalne pola bez konsumenta, który by je liczył, to formularz bez
celu. Jeśli kiedyś pojawi się reguła „pokaż dni z odczytem powyżej konsensusu”, dojdzie wtedy, z tym konsumentem.

**3. Agent zmienia notatkę polem `annotate: [{id, note}]` w `draw_on_chart`, a nie przez `remove` + `add`.**
Skasowanie i postawienie zmienia identyfikator, na który powołuje się reguła alertu (`drawing_distance`), i chwilę
powstania. `annotate` przechodzi przez tę samą transakcję i te same odmowy co `hide`/`show`: nieistniejący
identyfikator albo konflikt z `remove`. `note: null` albo `""` zdejmuje notatkę.

**4. Rysunek z notatką otwiera modal, rysunek bez notatki otwiera kartę.** Karta ma 224 px szerokości, a notatka
jest tekstem do czytania, więc ucięta w karcie traci sens. Rozważone dwie inne drogi:
- modal dla każdego rysunku: zabiera szybki rzut oka „co to za linia” przy obiekcie, który spec
  `terminal-chart-objects` zbudował celowo;
- karta z rozwijaną notatką: dwa kliknięcia do treści, o którą chodzi.

Modal (`DrawingNoteDialog`) jest zbudowany na `ModalShell` i niesie to samo co karta (opis, Edytuj, Zgaś, Usuń)
oraz notatkę, którą renderuje ten sam komponent Markdown co `MessageBody`, bez surowego HTML. „Dodaj notatkę” w
karcie otwiera ten sam modal w trybie edycji. Wskazanie dalej trzyma jeden stan `selected`. Modal i karta to dwa
widoki tego samego stanu, więc zamknięcie każdego z nich zdejmuje wskazanie. Widok ustala się w chwili wskazania i
trzyma do jego zdjęcia: kliknięcie w rysunek z notatką na wykresie otwiera modal, a wybór z listy obiektów otwiera
kartę z przyciskiem „Note ¶”. Notatka dopisana przez agenta w trakcie nie zamienia więc karty, w której operator
pisze, na modal, a modal nie zasłania edytora w wierszu listy.

**5. `SpanPrimitive` w `packages/tc-chart`, rysowany pod serią.**
- Widok panelu ma `zOrder: "bottom"`, więc świece są czytelne przez pas.
- `hitTest` pasa zwraca `zOrder: "bottom"`, więc biblioteka przy nakładaniu wybiera obiekt z ceną (`"normal"`). To
  jest wymóg „poziom wewnątrz pasa” bez własnego rozstrzygania w `Chart.tsx`.
- Szerokość ma minimum 1 świecy. Pas węższy niż świeca rysuje się jako linia w świecy, która go zawiera. Koniec
  pasa jest wyłączny: dzień od 00:00 do następnej 00:00 to jedna świeca D1, a nie dwie.
- Chwila trafia do świecy, która ją zawiera, a nie do najbliższej. `timeToIndex(…, true)` biblioteki odpowiada na
  chwilę między świecami następną świecą, a na chwilę po ostatniej świecy ostatnią, więc `SpanPrimitive` sam cofa
  się o świecę. Chwila po otwarciu najnowszej świecy leży w niej, dopóki ta trwa; długość świecy to najkrótsza z
  kilku ostatnich przerw. Pas, którego oba końce leżą po tej samej stronie wczytanego zakresu, nie jest rysowany
  wcale. Rozstrzyga się to na indeksach świec, nie na współrzędnych.
- Znak notatki (`¶` w chipie etykiety) daje jedna funkcja `drawingCaption(label, hasNote)` w `drawingStyle.ts`,
  którą wołają terminal i strona wykresu iOS. Prymitywy dostają gotowy podpis, więc żaden nie musi wiedzieć o
  notatce i nie powstają cztery kopie tej reguły.

**6. `PatchDrawingIn` dostaje `note`, `start` i `end`.** `note: None` znaczy „zostaw”, a `""` znaczy „zdejmij”.
`start` i `end` przyjmuje tylko pas: przy innym kształcie odpowiedzią jest 422 nazywające kształt, tak jak dziś
przy `top` dla poziomu. Nazwy to `start`/`end`, a nie `from`/`to`, bo `from` jest słowem kluczowym w Pythonie i
`ChartZoneOut` potrzebuje do niego aliasu. W `ChartSpanOut` pola też nazywają się `start`/`end`.

**7. Nowa rewizja promptu w migracji, tak jak zrobiły to 0008 i 0009.** Akapit o rysunkach opisuje cztery kształty,
notatkę i `annotate`. Opis schematu narzędzia mówi to samo przy polach.

## Risks / Trade-offs

- [Sufit 100 rysunków na symbol] Pasy kalendarzowe to ok. 20 rocznie (8 × FOMC i 12 × CPI). Przy ręcznych
  poziomach sufit będzie widoczny za 3–4 lata. → Sufit zostaje bez zmian, a odmowa mówi o nim wprost. Jeśli zacznie
  przeszkadzać, właściwą odpowiedzią jest warstwa kalendarza z Non-Goals, a nie podniesienie sufitu.
- [Klient sprzed zmiany] Zainstalowana wcześniej aplikacja iOS pomija nieznany `kind` (`toDrawing` zwraca `null`),
  więc nie upada, tylko nie pokaże pasa. Terminal wdraża się razem z workbenchem.
- [Markdown od modelu w notatce] Treść renderuje się bez surowego HTML i z tym samym `urlTransform` co rozmowa, w
  terminalu i w iOS.
- [Wymiana `CHECK` na żywej tabeli] Tabela ma najwyżej kilkaset wierszy, a `ALTER` pod blokadą doradczą łańcucha
  `agent` trwa milisekundy.

## Migration Plan

Migracja `0017` łańcucha `agent` (dodanie `note`, `price_a` NULL-able, wymiana więzów, prompt `v13`) wykonuje się w
`lifespan` workbencha jak każda. Wdrożenie nie wymaga kroku operatora. Downgrade najpierw kasuje wiersze
`kind = 'span'`, potem przywraca `NOT NULL` i stare więzy. Kontrakty terminala, pocketa i iOS regeneruje skill
`contract-sync` w tym samym PR.
