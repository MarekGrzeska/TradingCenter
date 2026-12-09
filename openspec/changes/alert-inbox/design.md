## Context

Każde odpalenie reguły jest już wierszem `fires` w bazie `alerts`: pełny tekst (najdłuższy dziś 16 000 znaków, streszczenie
filmu), `state` Telegrama, `push_state`, `automation_state`. Brakuje trzech rzeczy: odczytu wszystkich odpaleń naraz (dziś
tylko `GET /rules/{id}/history`, 30 najnowszych jednej reguły), trwałości (`fires.rule_id … ON DELETE CASCADE`) i linku do
odpalenia (push niesie dziś `link_of(...)`: wykres, artefakt albo `signals/<fire id>`).

Zdarzenia `youtube.film.read`, `teams.run.finished`, `automations.run.finished`, `social.*` już przechodzą przez reguły,
więc archiwum dostaje je bez zmian w innych pakietach. Aplikacja iOS ma w Archiwach cztery segmenty (`ArchivesScreen.tsx`)
i parser linków pushu (`push/links.ts`), który ignoruje nieznany adres.

## Goals / Non-Goals

**Goals:**

- Jedno źródło prawdy: archiwum to `fires`, bez drugiej tabeli i bez kopiowania tekstu.
- Link pushu działa także dla starszego buildu aplikacji, który nowego adresu nie zna — nie może prowadzić donikąd.

**Non-Goals:**

- Retencja i przycinanie starych odpaleń: przy ~300 wierszach na kilka tygodni to kwestia lat.
- Ekran w terminalu; pocket.

## Decisions

### 1. Odpalenie zapamiętuje nazwę reguły i miejsce, a klucz obcy przestaje kasować

Migracja `alerts/0010`: `fires.rule_name text`, `fires.target text` (link miejsca: wykres, artefakt, albo `NULL`),
uzupełnione dla istniejących wierszy z `rules` i `link_of` tak jak dziś liczy go `delivery.py`; `rule_id` staje się
`NULL`-owalny z `ON DELETE SET NULL`. Zapis odpalenia wypełnia oba pola w tej samej transakcji, która je tworzy.

Alternatywa: osobna tabela archiwum kopiowana przy doręczeniu. Odrzucona — dwa miejsca z tym samym tekstem i drugi zapis na
każde odpalenie, a `fires` już jest tym archiwum. Alternatywa: miękkie usuwanie reguł (`deleted_at`). Odrzucona — każde
zapytanie o reguły musiałoby je filtrować, a ograniczenia unikalności `fires` i tak trzymają się `rule_id`.

`fires_one_per_event UNIQUE (rule_id, event_id)` i `fires_one_per_edge` przy `rule_id = NULL` przestają wiązać, ale wiersz
bez reguły nigdy nie dostaje nowego rodzeństwa, więc to nie luka.

### 2. Push linkuje do odpalenia: `tradingcenter://alerts/fires/<id>`

`link_of` dla odpalenia zwraca adres odpalenia; dotychczasowe miejsce idzie do `fires.target` i do odpowiedzi trasy.
Notatki o zapisie reguły przez agenta (`alerts/rules/<id>`) zostają bez zmian — to nie odpalenia.

Starszy build nie zna `alerts/fires/…`: `parsePushLink` zwróci `null` i dotknięcie tylko otworzy aplikację. Akceptowalne,
bo build Release i tak idzie razem z wdrożeniem (jeden telefon operatora); w zadaniach build przed wdrożeniem backendu.

### 3. Trasy: `GET /fires` i `GET /fires/{id}`

`GET /fires?before=<fire id>&limit=50` → `FirePageOut { items: FireSummaryOut[], next: int | null }`; kursor po `id`, nie
po czasie (`id` rośnie z `created_at`, jest unikalny, więc strona nie gubi wierszy o tej samej chwili). `FireSummaryOut`
niesie początek tekstu (200 znaków), nie cały — lista ma być lekka. `GET /fires/{id}` → `FireDetailOut` z pełnym tekstem i
`target`. Obie za tym samym `caller_access` i rolą `admin` co `/rules`.

Koszt: `SELECT … FROM fires WHERE id < $1 ORDER BY id DESC LIMIT 50` po kluczu głównym — C0/C1, tylko na żądanie ekranu.
Indeks po `created_at` niepotrzebny przy kursorze po `id`.

### 4. iOS: segment, lista z doczytywaniem, widok jako arkusz

`AlertsPane` w `archives/` na `useInfiniteQuery` (`next` jako kursor), widok alertu jako arkusz jak w Artefaktach. Wejście
z pushu: `PushBridge` dla `{ kind: "fire", fireId }` przełącza na Archiwa → Alerty i otwiera arkusz — ten sam wzór co
`useArtifactTarget`. Przycisk miejsca parsuje `target` tym samym `parsePushLink`, więc wykres i artefakt otwierają się
jak z pushu.

Segment ukryty dla `viewer` po `me.roles` jak dziś zakładka Automatyka; trasa i tak odmawia.

## Risks / Trade-offs

- [Archiwum rośnie bez końca] → kursor po kluczu głównym kosztuje tyle samo przy 300 i 300 000 wierszach; retencja, gdy
  `fires` przekroczy rozmiar, który ktoś zauważy w `system-review`.
- [Usunięcie reguły już nie czyści jej historii, a operator mógł na to liczyć] → opis `delete_alert_rule` i potwierdzenie w
  terminalu mówią to wprost.
- [Push dla starego buildu nie otwiera wykresu] → build Release przed wdrożeniem (zadania).

## Migration Plan

Migracja `0010` dodaje kolumny, uzupełnia je i zmienia klucz obcy w jednej transakcji pod zamkiem pakietu (8120) — tabela
ma setki wierszy. Wycofanie: `downgrade` przywraca `CASCADE` po usunięciu odpaleń bez reguły; nowe trasy znikają z obrazem.
