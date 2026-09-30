## Context

`social_data/news` zbiera 15 feedów pętlą z taktem 30 s i zapisuje `summary` (lead) oraz `content`, czyli
treść wtedy, gdy feed ją niesie. Pomiar z 30 września, wykonany z domowego IP naszym User-Agentem na
trzech najnowszych artykułach każdego źródła, ekstraktorem `trafilatura`:

| Źródło | Wynik |
|---|---|
| Iran International | 7,2–29,5 tys. znaków |
| Tehran Times `/news/` | 2,8–9,2 tys. znaków (strony `/photo/` dają 0) |
| Middle East Eye | 0,9–1,3 tys. znaków (linki w feedzie to wpisy relacji, krótkie z natury) |
| IRNA | 70 znaków: strona przejściowa z przekierowaniem skryptem |
| BBC, Al Jazeera | `robots.txt` i regulamin zakazują zbierania |
| NYT | 403 |
| Google News | link prowadzi na `consent.google.com` |

Guardian publikuje darmowe API (Open Platform) z `bodyText`. Limity klucza deweloperskiego (~1 zapytanie/s,
~500 dziennie) są **przeczytane, nie zmierzone**. Motywacja: `proposal.md`.

## Goals / Non-Goals

**Goals:** pełny tekst tam, gdzie wolno, bez spowalniania zbioru; wyłączanie źródeł jedną flagą; żadnego
adresu z cudzego dokumentu pobieranego bez sprawdzenia.

**Non-Goals:** parser dedykowany jednemu portalowi; ponowne pobieranie treści, gdy artykuł zostanie
zaktualizowany (treść jest pobierana raz); dopełnianie źródeł wyłączonych.

## Decisions

### 1. Wpis źródła: `enabled` i `body`

`NewsSource` dostaje dwa pola:

- `enabled: bool`,
- `body: Feed | GuardianApi | Page(hosts=...) | None`.

`Page` wymienia hosty, z których wolno pobrać stronę, i to jest cała lista dozwolonych adresów (decyzja 4).
Źródło wyłączone nie jest przekazywane pętli zbioru ani deklarowane w `news_sources`. Odczyty zawężają
się do `source = ANY(enabled_ids)`, a zbiór identyfikatorów włączonych liczy się z tej samej listy.

**Odrzucona alternatywa:** usunięcie wpisów. Operator chce móc wrócić, a ich newsy są w bazie pod
identyfikatorem, który przy ponownym dodaniu musiałby być ten sam.

### 2. Stan treści w bazie, dopełnianie osobną pętlą

Migracja `0005` dodaje pięć kolumn:

- `body_status` (`pending` | `fetched` | `failed` | `not_applicable`),
- `body_source` (`feed` | `api` | `page`, nullable),
- `body_reason`,
- `body_attempts`,
- `body_next_at`,

oraz częściowy indeks `(body_next_at) WHERE body_status = 'pending'`. Istniejące wiersze dostają `pending`.
Przy starcie pętla dopełniania jednym `UPDATE` przestawia na `not_applicable` wiersze źródeł bez sposobu
na treść oraz starsze niż 3 dni, z powodem.

Stan przy insercie zależy od `body` źródła:

| `body` źródła | Stan przy insercie |
|---|---|
| `Feed`, `content` niepuste | `fetched/feed` |
| `Feed`, `content` puste | `not_applicable` |
| `GuardianApi` z kluczem, `Page` | `pending` |
| `GuardianApi` bez klucza | `not_applicable` („brak klucza API”) |

Pętla `news-body` ma własny heartbeat pod istniejącym alertem `loop_passes_late`. Budzi się co 30 s
i bierze do 6 newsów `pending` z `body_next_at <= now()`, najnowsze najpierw, najwyżej 2 na źródło.
Pobiera je sekwencyjnie per host, z odstępem co najmniej 5 s. Porażka zwiększa `body_attempts` i przesuwa
`body_next_at` (5 min, 30 min, 2 h). Po trzeciej próbie news dostaje `failed` z powodem.

**Odrzucone alternatywy:**

- **Dopełnianie w pętli zbioru.** Strona artykułu to sekundy, a feed to takt 30 s. Wolna strona
  opóźniałaby zbiór, czyli to, co mierzymy.
- **Dopełnianie przy odczycie.** Treść zależałaby od tego, kto i kiedy patrzył, a to jest ten sam błąd,
  który `social-data-ingest` zakazał dla zbioru.

### 3. Ekstraktor: `trafilatura`, w wątku

Ekstraktor to `trafilatura.extract(html, include_comments=False, favor_precision=True)`, wołany przez
`asyncio.to_thread`, bo to CPU i `lxml`, a pętla zdarzeń obsługuje też REST. Wyciąg jest odrzucany, gdy:

- jest krótszy niż lead,
- ma mniej niż 400 znaków.

Obie reguły chronią przed stroną przejściową IRNA, stronami `/photo/` Tehran Times i banerami zgody.

**Odrzucone alternatywy:**

- **`readability-lxml`.** Słabsza na stronach z wieloma blokami (Iran International).
- **Selektory CSS per portal.** N parserów, każdy psujący się po cichu przy redesignie.

`trafilatura` to nowa zależność: `lxml`, `htmldate`, `courlan`, `justext`. Parsuje HTML, nie XML, więc
ryzyko XXE, przed którym `defusedxml` chroni parser feedów, tu nie występuje.

### 4. Adres z feedu nie jest pobierany bez sprawdzenia

Link newsa pochodzi z cudzego dokumentu. Przed żądaniem sprawdzane jest, że:

- schemat to `https`,
- host jest dokładnie na liście `Page(hosts=...)` źródła,
- bez portu innego niż 443 i bez danych logowania w URL.

Klient ma `follow_redirects=False`: przekierowanie jest sprawdzane tą samą regułą i wykonywane najwyżej
raz. Ciało jest czytane strumieniowo do 2 MB. Adres, który nie przejdzie sprawdzenia, oznacza news jako
`failed` („link poza źródłem”) bez żadnego żądania.

**Odrzucona alternatywa:** blokowanie adresów prywatnych (IP z zakresów RFC 1918 po rozwiązaniu DNS).
Lista dozwolonych hostów jest ściślejsza i prostsza. Blokada zakresów zostawia wyścig DNS (rebinding)
i sprawdza wszystko, czego nie znamy, zamiast tylko tego, co znamy.

### 5. Guardian przez API, a nie przez stronę

`guid` z feedu Guardiana to adres artykułu (`https://www.theguardian.com/<path>`). Klient woła
`https://content.guardianapis.com/<path>?show-fields=bodyText&api-key=…`, a host API jest stały w kodzie,
nie brany z feedu. Klucz to `SOCIAL_GUARDIAN_API_KEY`.

**Pułapka platformy:** odwołanie App Service do sekretu Key Vault, którego nie ma, **nie** daje pustej
wartości. Daje dosłowny napis `@Microsoft.KeyVault(...)`. Ustawienie o takim prefiksie jest więc
traktowane jak brak klucza, z powodem mówiącym o nierozwiązanym sekrecie, zamiast wysyłania go do
Guardiana jako klucza. Klucz MUST NOT trafić do logu ani do `body_reason`: URL zapytania jest logowany
bez parametru `api-key`.

**Odrzucona alternatywa:** pobieranie strony Guardiana. `robots.txt` Guardiana zastrzega użycie treści,
a API jest drogą, którą sam wydawca daje do tego celu.

### 6. Kontrakt

`NewsItemOut` dostaje `body_status`, `body_source` i `body_reason`, zawsze obecne. `content` bez zmian:
pełny tekst tam, gdzie jest.

`GET /news` i `GET /news/sources` pomijają źródła wyłączone. `source=<wyłączone>` daje pustą listę.
Terminal i pocket pokazują treść, gdy `fetched`, a przy `pending` pokazują „pełny tekst przyjdzie”.

## Risks / Trade-offs

- **[Portal zmienia układ strony]** → Wyciąg robi się krótki albo pusty. Reguła „krótszy niż lead lub
  < 400 znaków” zamienia to w `failed` z powodem, zamiast zapisywać śmieci. W zestawieniu źródeł widać
  liczbę `failed`.
- **[Ruch na stronach wydawców]** → Ok. 150–250 stron dziennie łącznie na trzy portale, najwyżej 2 na
  przebieg na źródło, co najmniej 5 s odstępu. Mniej niż czytelnik z otwartą kartą.
- **[Azure blokuje, a dom nie]** → Tak było z Times of Israel. Pomiar był z domowego IP, więc pierwszy
  dzień na produkcji rozstrzygnie. Źródło, którego strony dają 403 z Azure, dostaje `Page` wyłączone we
  wpisie, a nie obejście.
- **[Prawo autorskie]** → Pełny tekst jest trzymany do prywatnego czytania, z retencją 28 dni, wyłącznie ze
  źródeł bez zakazu. Zmiana z modelem musi to rozważyć osobno: Guardian zastrzega użycie przez LLM.
- **[Backlog po migracji]** → Istniejące wiersze z 3 dni to ok. kilkaset stron. Przy 6 na 30 s to ok.
  pół godziny spokojnego nadrabiania.

## Migration Plan

1. Operator zakłada klucz Guardian Open Platform, wpisuje go do Key Vault
   (`az keyvault secret set --name guardian-api-key`), potem robi `apply` dodające
   `SOCIAL_GUARDIAN_API_KEY`. Może to zrobić przed merge albo po nim: bez klucza Guardian zostaje przy
   leadzie (decyzja 5).
2. Merge → deploy. Migracja `0005` jest addytywna. Pętla `news-body` rusza i nadrabia 3 dni.
3. Sprawdzenie: w zestawieniu 6 źródeł. Karty Iran International i Tehran Times mają pełny tekst po kilku
   minutach, a Guardian po ustawieniu klucza.

Wycofanie: obraz sprzed migracji nie wstanie (`schema_version`), więc wycofanie to nowy commit. Włączenie
wyłączonego źródła albo wyłączenie dopełniania dla źródła to jedna zmiana wpisu.
