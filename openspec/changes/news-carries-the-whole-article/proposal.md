## Why

Po pierwszym dniu na produkcji większość newsów ma tylko zajawkę: pełny artykuł niesie w RSS jedynie
Axios, a operator chce czytać cały tekst w aplikacji. Pomiar z 30 września rozstrzygnął, gdzie da się
go zdobyć uczciwie:

- **Guardian** ma oficjalne darmowe API z pełnym tekstem.
- **Iran International** i **Tehran Times** oddają stronę artykułu, z której ogólny ekstraktor wyciąga
  7–29 tys. znaków. **Middle East Eye** oddaje wpisy relacji, które są krótkie z natury.
- **BBC**, **NYT** i **Al Jazeera** wprost zakazują automatycznego zbierania albo stoją za paywallem.
- **Google News** nie prowadzi do wydawcy bez dekodowania linku.
- **IRNA** odpowiada stroną przejściową z przekierowaniem skryptem, czyli ochroną przed automatami.

Operator zdecydował: pełny tekst tam, gdzie wolno, a źródła bez takiej możliwości wyłączyć i nie
pokazywać, zamiast je kasować.

## What Changes

- **Źródło może być wyłączone.** Wyłączone nie jest pobierane, nie występuje w zestawieniu i jego newsy
  nie są wydawane, a to, co zebrano, zostaje w bazie do końca retencji. Włączenie z powrotem to zmiana
  jednej flagi.
- **Wyłączone na start (9):** `aljazeera`, `bbc-world`, `bbc-middleeast`, `nyt-world`, `nyt-middleeast`,
  `google-news-iran`, `google-news-hormuz`, `google-news-timesofisrael`, `irna`.
- **Włączone (6):** `guardian-iran`, `guardian-middleeast`, `axios`, `iranintl`, `tehrantimes`,
  `middleeasteye`.
- **Każde źródło deklaruje, skąd bierze pełny tekst:** z feedu (Axios), z oficjalnego API (Guardian) albo
  ze strony artykułu (Iran International, Tehran Times, Middle East Eye). Pakiet dopełnia treść raz na news,
  po zobaczeniu, w osobnym przebiegu, który nie opóźnia zbioru.
- **Stan treści przy każdym newsie:** czeka, pobrana, nie da się, i skąd pochodzi. Ekran mówi, czy pełny
  tekst jeszcze przyjdzie.
- **Wymóg „pakiet nie pobiera stron artykułów” zostaje odwrócony** dla źródeł, które na to pozwalają,
  i tylko dla nich.
- **Poza zakresem:** model, alerty, relacje na żywo jako całość, grupowanie tego samego newsa z wielu
  źródeł. Źródła wyłączone nie dostają zastępczego sposobu (Google News, proxy, udawana przeglądarka).

## Capabilities

### New Capabilities

- `social-data-news-body`: skąd pakiet bierze pełny tekst newsa, kiedy i ile razy, na jakich warunkach
  pobiera stronę, czego nie pobiera nigdy, oraz stan treści przy newsie.

### Modified Capabilities

- `social-data-news-ingest`:
  - „Źródło jest wpisem” zyskuje flagę włączenia.
  - „Zapisywane jest wszystko” traci zakaz pobierania stron, który teraz przejmuje `social-data-news-body`.
- `social-data-news-api`: stan źródeł i lista newsów obejmują wyłącznie źródła włączone, a news niesie
  stan i pochodzenie treści.
- `terminal-news`: karta mówi, czy pełny tekst jest, przyjdzie, czy go nie będzie. Pocket nie ma specy
  (jak dotąd), praca nad nim jest w `tasks.md`.

## Impact

- **Workbench / `social_data`:**
  - migracja `0005`: stan treści przy newsie,
  - `news/sources.py`: flaga włączenia i sposób na treść,
  - nowy przebieg dopełniania treści,
  - klient Guardian API,
  - ekstraktor treści strony, czyli nowa zależność `trafilatura`,
  - kontrakt i odczyty filtrujące wyłączone źródła.
- **Terminal i pocket:** regeneracja kontraktu i stan treści na karcie.
- **Ustawienie i operator:** `SOCIAL_GUARDIAN_API_KEY`. Klucz zakłada operator (open-platform.theguardian.com),
  wpisuje go do Key Vault i robi `apply`. **Brak klucza jest stanem wspieranym**: Guardian zostaje
  z leadem z feedu, a ekran to mówi. Kolejność ustawienie → obraz nie jest więc wymagana.
- **Baza:** ok. 5–30 KB na news ze źródeł z pełnym tekstem, przy ok. 150–250 takich newsach dziennie
  i 28 dniach retencji to ok. 100–200 MB.
- **Pominięte artefakty:** żadne.
