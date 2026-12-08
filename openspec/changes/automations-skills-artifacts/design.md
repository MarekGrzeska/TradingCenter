## Context

Co już jest i na czym ta zmiana stoi:

- **Agent na serwerze** (`modules/claude-agent`): Claude Code na subskrypcji, jedna sesja w tmux, bez portu, bez
  powłoki, z siecią (`WebSearch`, `WebFetch`) i zapisem tylko do `out/`. Do workbencha sięga przez Caddy jako własna
  aplikacja z tokenem operatora. Dziś dziesięć powierzchni; `tc-chart-tools` wśród nich nie ma.
- **Kanał `tc-chat`** pokazał wzorzec „agent woła workbench, nigdy odwrotnie”: kolejka w bazie, długie czekanie
  narzędziem MCP, doręczenie najwyżej raz.
- **Alerty** mają dwa źródła reguł (wartość, zdarzenie), dwa kanały (Telegram, push), odpalenia zapisane przed wysyłką,
  czas martwy i sufit na godzinę. README pakietu mówi wprost, że reguła nie umie niczego uruchomić i że to jest
  miejsce na następną zmianę.
- **Archiwum newsów** pobiera 15 kanałów RSS co 120 s, źródło jest wpisem w `sources.py`. Nie trzyma autora i niczego
  nie ogłasza alertom (ogłaszają posty, filmy i biegi zespołów).
- **Skill `psv-us100`** zakłada powłokę: `curl` przez `r.jina.ai`, Pillow do odczytu stref z pikseli, `psv.py` do
  rysunków SVG i złożenia strony, Playwright do obejrzenia wyniku. Strona ładuje czcionki z Google Fonts.

Zmierzone 8 grudnia 2026 z komputera operatora: `comparic.pl/author/baczkowski-maksymilian/` i jego `/feed/` — 403
(Cloudflare), także z nagłówkiem przeglądarki; `comparic.pl/feed/` — 200, RSS, 20 pozycji z `dc:creator`, sięga ok.
6 godzin wstecz w ciągu dnia; strona autora przez `r.jina.ai` — 200.

## Goals / Non-Goals

**Goals:**

- Skill zapisany w bazie da się wykonać na serwerze bez operatora, o porze albo na zdarzenie.
- To, co bieg wytworzy, zostaje w bazie na serwerze i otwiera się w terminalu i w aplikacji iOS.
- Alerty i automatyzacje są jednym obiegiem: reguła uruchamia bieg, koniec biegu jest zdarzeniem dla reguły.
- Analiza PSV powstaje sama w kilka minut po publikacji artykułu.

**Non-Goals:**

- Powłoka na serwerze, wykonywanie skryptów ze skilla, instalowanie zależności przez bieg.
- Zapis na rachunku z biegu automatyzacji — demo ani realnym. Profil biegu ich nie zawiera i nie da się ich dodać.
- Wykonawca na modelach OpenAI (rozmowa, zespoły) — skille zostają do odczytu tylko dla Claude Code.
- Przeniesienie `przeglad-rana` i `podsumowanie-dnia` z `AGENT_CHECKINS` do automatyzacji (naturalny następny krok,
  osobna zmiana).
- Zarządzanie automatyzacjami z aplikacji iOS (tam: artefakty i powiadomienia), pocket, rola `viewer`.
- Wersjonowanie artefaktów, edycja artefaktu w przeglądarce, udostępnianie poza system.
- Równoległe biegi.

## Decisions

### 1. Jeden pakiet `automations`, cztery tabele-rodziny, jedna baza

Skille, automatyzacje, biegi i artefakty mają jedną regułę zapisu do opowiedzenia („co agent robi sam i co po tym
zostaje”) i łączą je klucze obce: bieg wskazuje rewizję skilla, artefakt wskazuje bieg. Osobny pakiet na artefakty
kosztowałby drugą bazę, rolę, łańcuch migracji, rekord wołających i kontrakt, a pierwszym, co by zrobił, byłoby
pytanie sąsiada o bieg. Artefakt spoza biegu (od agenta operatora przy biurku) mieści się w tej samej tabeli z pustym
`run_id`. Prefiks `/automations`, baza `automations`, klucz blokady 8140, montaż warunkowy jak YouTube, alerty i
strategie.

### 2. Wykonawca: osobny proces Claude Code na bieg, nie wspólna sesja i nie zespół

`runner` w kontenerze agenta uruchamia `claude -p` w katalogu biegu. Rozważone:

- **Wpisanie skilla do wspólnej sesji tmux** (jak check-iny albo kanał `tc-chat`) — najmniej kodu, ale sesja jest
  jedna i jednowątkowa: dziesięciominutowa analiza blokuje odpowiedzi na Telegramie, rozmowa operatora opóźnia bieg,
  konteksty się mieszają, a koniec biegu znamy tylko wtedy, gdy model pamięta o zgłoszeniu. Odrzucone.
- **Zespół albo rozmowa na OpenAI** — nie mają sieci, obrazów ani mechaniki skilli; trzeba by je zbudować i płacić za
  tokeny. Odrzucone.
- **Proces na bieg** — własny kontekst, własny profil narzędzi (najmniejszy potrzebny tej automatyzacji), koniec procesu
  jest końcem biegu, limit czasu to `kill`. Wybrane.

Zasada „tylko subskrypcja, nigdy klucz API” obejmuje runner tak samo jak sesję (`zero_api.py`).

### 3. Powłoki dalej nie ma; skill to tekst, a praca deterministyczna to narzędzia

Kontener trzyma login subskrypcji i pamięć tokenu operatora; bieg czyta tekst obcych (artykuł). Powłoka przy takim
wejściu to droga do wyniesienia obu. Skutki:

- Skill w bazie to `SKILL.md` i pliki **tekstowe** (wzorce, szablony, słowniki). Plik rozkładany jest w katalogu
  biegu, żeby Claude Code widział go jak zwykły skill; skryptów nikt nie uruchomi, więc magazyn ich nie przyjmuje.
- To, co `psv-us100` robi skryptem, przechodzi do narzędzi: MCP woła sesja sama (`tc_mcp.py` znika), rysunki SVG i
  złożenie strony robi magazyn artefaktów (decyzja 8), obejrzenie wyniku przestaje być potrzebne, bo składa kod.
- Odczyt stref z wykresu „po pikselach” (Pillow) nie ma odpowiednika: model czyta obraz okiem, z mniejszą dokładnością
  (ok. ±15 pkt zamiast ±5 na M5), a strona to mówi. Jeśli okaże się to za słabe, osobna zmiana doda narzędzie.

### 4. Runner pobiera, workbench nie woła

Kontener agenta nie ma portu i tak zostaje. Runner co minutę (wpis w crontabie obok check-inów, pod blokadą pliku)
woła `/automations/mcp` przez Caddy tokenem agenta: `claim_run` oddaje najwyżej jeden bieg i w tej samej instrukcji
oznacza go jako `running`; `finish_run` zamyka. MCP, a nie REST, z tego samego powodu co w `tc-chat`: rekord wołających
narzędzi już wpuszcza aplikację agenta. Opóźnienie startu do minuty jest bez znaczenia przy biegu, który trwa kilka.

Narzędzia runnera są na powierzchni widoczne także dla sesji, więc **rozróżnia serwer, nie ustawienia klienta**:
`claim_run`, `finish_run` i zapis artefaktu z biegu przyjmuje tylko aplikacja agenta
(`AUTOMATIONS_RUNNER_APPLICATION_IDS`), a zapis skilla i automatyzacji tylko terminal i Claude Code przy biurku
(`AUTOMATIONS_WRITER_APPLICATION_IDS`). Agent na serwerze, który po przeczytaniu obcego tekstu mógłby zmienić skill,
zmieniałby wszystkie przyszłe biegi — to jest wstrzyknięcie, które przeżywa rozmowę.

### 5. Trzy wyzwalacze; zdarzenie nigdy nie uruchamia biegu wprost

- **ręcznie** — „Uruchom teraz” w terminalu albo narzędzie `run_automation` (operator i jego Claude Code);
- **harmonogram** — godziny `HH:MM` i dni tygodnia w czasie warszawskim, zegar pakietu; pora, która minęła przy
  wyłączonym procesie, jest odrabiana w ciągu godziny, potem pomijana;
- **reguła alertu** — reguła niesie nazwę automatyzacji i przepis na wejście z atrybutów odpalenia.

Zdarzenie nie uruchamia automatyzacji bez reguły, bo reguła już ma wszystko, czego uruchamianie potrzebuje: filtr na
atrybutach, czas martwy, sufit na godzinę, historię odpaleń i miejsce w terminalu, gdzie operator to widzi. Druga
subskrypcja zdarzeń w pakiecie automatyzacji byłaby tą samą mechaniką napisaną drugi raz. Przy okazji każde źródło
reguły — cena przy rysunku, formuła, film, post — staje się wyzwalaczem bez dodatkowej pracy.

### 6. Uruchomienie automatyzacji to trzeci kanał reguły

Jak push obok Telegrama: kolumna na regule (`automation`, `automation_input`), osobny stan na odpaleniu
(`automation_state`: `started` · `refused` z powodem · puste), żaden kanał nie wstrzymuje innego. Reguła, która tylko
uruchamia, nikomu nie mówi i jest poprawna — ograniczenie „reguła komuś mówi” staje się „reguła komuś mówi albo coś
uruchamia”. `automation_input` to mapa pól na szablony z tymi samymi slotami co treść (`{"url": "{url}"}`), sprawdzana
przy zapisie wobec schematu typu zdarzenia i schematu wejścia automatyzacji. Pakiet alertów woła pakiet automatyzacji
klientem z montażu (`POST /automations/runs` w procesie), z kluczem `alerts:fire:<id>` — jedno odpalenie, najwyżej
jeden bieg, także po ponowieniu.

**Pętla.** Reguła, której źródłem jest `automations.run.finished`, MUST NOT uruchamiać automatyzacji: bieg, który
kończąc się uruchamia bieg, jest błędem zapisu, nie funkcją. Do tego sufit dzienny biegów w pakiecie automatyzacji.

### 7. Czujnikiem Comparic jest archiwum newsów

Źródło `comparic` → `https://comparic.pl/feed/`, co 120 s jak pozostałe. Własny „obserwator strony” w pakiecie
automatyzacji byłby drugim kolektorem RSS. Trzeba dołożyć dwie rzeczy: pole `author` w newsie (z `dc:creator`) i
publikację zdarzenia `social.news.arrived` (atrybuty: `source`, `publisher`, `author`, `title`, `url`). Ogłaszają
tylko źródła z flagą `announce` we wpisie — na start samo `comparic` — żeby 15 kanałów nie zalało tabeli zdarzeń
nagłówkami, na które nikt nie ma reguły. Znacznik „ogłoszony” stawiany po przyjęciu przez alerty, jak przy postach.

Okno „5–8 rano” nie jest potrzebne jako ustawienie: obieg jest zdarzeniowy, artykuł o 5:40 daje bieg przed 5:43.
Reguła filtruje `source = comparic` i `title contains "Strategia PSV"`; warunek na autora dochodzi po pierwszym
zobaczonym artykule, gdy będzie znana pisownia z feedu.

### 8. Artefakt jest bezwładny, a stronę składa magazyn

**Przechowywanie.** `artifacts` (metadane: tytuł, rodzaj `html`·`markdown`, kolekcja, streszczenie, adres źródła, bieg,
autor, rozmiar) i treść w osobnej tabeli, żeby lista nigdy jej nie czytała. Sufit 2 MB na artefakt. Artefakty są
dopisywane, nie nadpisywane; usuwa tylko operator. Bez retencji — to wynik pracy, nie strumień.

**Bezpieczeństwo podglądu.** Treść pisał model po lekturze obcego tekstu i ogląda ją zalogowany operator, więc:

- w terminalu `iframe` z `sandbox` bez `allow-scripts` i bez `allow-same-origin`, treść przez `srcdoc`, z dopisaną
  polityką `default-src 'none'; style-src 'unsafe-inline'; img-src data:`;
- w iOS `WebView` z wyłączonym JavaScriptem, bez dostępu do plików, nawigacja poza dokument otwiera Safari po dotknięciu;
- przy zapisie magazyn **odmawia** skryptu, atrybutów zdarzeń, `javascript:` i każdego zasobu z sieci (`src`, `href`
  arkusza, `@import`, `url(http…)`), z powodem dla modelu. Obrazek z adresem w sieci to kanał wyniesienia danych w
  chwili otwarcia. Ścianą jest podgląd; odmowa przy zapisie jest po to, żeby artefakt był samowystarczalny.

Czcionki z Google Fonts odpadają razem z siecią: strona idzie na czcionkach systemowych, a styl domu w magazynie ma je
na liście awaryjnej.

**Składanie.** `save_artifact` przyjmuje samo ciało (`body_html`), nazwę stylu (`house` — CSS z
`docs/style-template.html`, w pakiecie) i listę rysunków: `{id, symbol, resolution, from, to, levels[]}`. Magazyn
wstawia styl, renderuje rysunki do SVG ze świec i podmienia `@@FIG1@@`. To jest `psv.py svg` i `assemble`
przeniesione do kodu z testami. Model nie przepuszcza przez kontekst 60 kB SVG ani arkusza stylów. Świece pakiet
dostaje od montażu jako źródło (`CandleSource`), jak alerty dostają `ToolSource` — żadnego importu `market_data`.

### 9. Skill: niezmienne rewizje, bieg pamięta swoją

`skills` (nazwa, opis) → `skill_revisions` (numer, `SKILL.md`, autor, czas) → `skill_files` (ścieżka, treść, do 256 kB,
tylko tekst). Zapis tworzy rewizję; bieg zapisuje numer, którego użył, więc dwa biegi dają się porównać, a zmianę
skilla widać w historii. Automatyzacja wskazuje skill po nazwie i bierze najnowszą rewizję w chwili odbioru biegu.
Skill z repozytorium wgrywa `scripts/skill_push.py <katalog>` przez `save_skill` (tokenem z `mcp_token.py`), więc
autorem może dalej być edytor przy biurku — prawdą jest baza.

### 10. Bieg: stany, czas, zguba

`queued → running → completed | failed | cancelled | expired`.

- Odbiór oznacza `running` w instrukcji, która czyta — najwyżej raz. Bieg zgubiony między workbenchem a runnerem
  kończy jako `failed: lost`, nie jest powtarzany: skill czyści wykres przed rysowaniem i drugi przebieg w połowie
  pierwszego byłby gorszy niż brak.
- `queued` dłużej niż `max_delay_minutes` automatyzacji (domyślnie 120) → `expired`. Analiza artykułu spóźniona o
  godzinę jest dalej warta zrobienia; spóźniona o pół dnia nie.
- `running` dłużej niż limit czasu automatyzacji (domyślnie 20 min) plus zapas → `failed: lost`, wymiatane przez zegar
  pakietu. Runner sam zabija proces po limicie i zgłasza `failed: timeout`. Restart kontenera o 04:00 trafia przed
  porannym oknem.
- Jeden bieg naraz (blokada runnera), kolejka w kolejności zgłoszeń. Ten sam klucz źródła (`alerts:fire:<id>`,
  `schedule:<id>:<data> <pora>`) to ten sam bieg.
- `AUTOMATIONS_MAX_RUNS_PER_DAY` (domyślnie 20) — odmowa z powodem, widoczna na odpaleniu reguły.
- Koniec biegu jest ogłaszany alertom wymiataniem ze znacznikiem w wierszu, jak biegi zespołów:
  `automations.run.finished` z `automation`, `status`, `reason`, `started_by`, `artifact_id`, `artifact_title`; gotowa
  treść niesie link `tradingcenter://artifacts/<id>` i adres w terminalu.

Wynik `claude -p --output-format json` (tekst końcowy, liczba tur, czas, błąd) trafia do wiersza biegu; pełny
transkrypt zostaje w kontenerze na tydzień, do diagnozy.

### 11. Profil narzędzi biegu

Automatyzacja wymienia narzędzia z nazwy (`mcp__tc-market__get_candles`, `mcp__tc-chart-tools__draw_on_chart`,
`WebFetch`, …). Runner renderuje z tego plik ustawień i `.mcp.json` biegu: tylko wymienione powierzchnie, wszystko inne
niedostępne bez pytania. Ustawienia idą flagą `--settings`, nie jako `.claude/settings.json` katalogu: Claude Code
pomija `permissions.allow` projektu w katalogu bez przyjętego zaufania (0.1). Polecenie biegu to
`claude -p … --output-format json --setting-sources project --strict-mcp-config --mcp-config .mcp.json --settings
<plik> --permission-mode dontAsk --max-turns N`: bez ustawień użytkownika kontenera, a więc bez jego `enabledPlugins` —
wtyczka Telegrama agenta nie startuje drugi raz i nie odbiera połowy wiadomości. Zapis sprawdza listę wobec zamkniętego zbioru dozwolonych w biegach: odczyty
archiwów, rysunki, `save_artifact`, sieć, `Read`. Zapisy rachunku, `send_telegram_message`, `run_team`, zapis reguł
alertów i zapis skilli nie są w tym zbiorze i nie da się ich wpisać. Bieg nie ma kanałów (Telegram, `tc-chat`): nie
ma kogo zapytać, a `CLAUDE.md` biegu mówi, że pytanie kończy się porażką z powodem.

### 12. Ekrany

Terminal: „Automations” (grupa Trading; trzy panele: automatyzacje z ostatnim biegiem, skille z rewizjami i edytorem
tekstu, biegi z powodem zakończenia) i „Artifacts” (grupa Data; lista z filtrem kolekcji, podgląd obok, usuń).
Reguła w „Alerts” dostaje pole automatyzacji i stan uruchomienia w historii odpaleń. iOS: segment „Artefakty” w
„Archiwach”, podgląd na pełnym ekranie, link z powiadomienia otwiera artefakt.

## Risks / Trade-offs

- **`claude -p` w przypiętej wersji może nie czytać skilla z katalogu biegu albo wymagać dialogu zaufania** → zadanie
  0.1 sprawdza to na serwerze, zanim powstanie reszta; zapasem jest podanie treści `SKILL.md` wprost w poleceniu.
- **Obrazy wykresów bez powłoki** → 0.2: czy `WebFetch` zapisuje PNG do pliku, który `Read` pokaże modelowi. Jeśli
  nie, analiza powstaje z samego tekstu artykułu (większość poziomów autor podaje w tekście), baza jest mierzona z
  czasu publikacji i ekstremów sesji, a strona mówi, czego brakuje. Narzędzie zwracające obraz z dozwolonej domeny
  byłoby osobną zmianą — workbench pobierający cudze adresy to nowa powierzchnia.
- **Cloudflare po stronie serwera** → 0.3: `comparic.pl/feed/` z adresu VPS. Times of Israel odpowiada 403 z adresów
  chmury i tego nie obchodzimy; tu zapasem jest Google News `site:comparic.pl` z opóźnieniem agregatora.
- **`r.jina.ai` jest cudzą usługą bez umowy** → gdy odmówi, bieg kończy się porażką z powodem, a reguła na
  `automations.run.finished` mówi o tym operatorowi; analiza z ręki przy biurku dalej działa.
- **Limity subskrypcji są wspólne z rozmową** → jeden bieg naraz, sufit dzienny; nieudany bieg z powodu limitu jest
  widoczny jako powód, nie cisza.
- **Dokładność bez pikseli** (decyzja 3) → strona podaje dokładność; operator widzi rysunki na wykresie i poprawia.
- **Dwie nieodarchiwizowane zmiany ruszają alerty** (`agent-alert-rules`, `ios-alert-rules`) → delty tej zmiany są
  wyłącznie ADDED, kolejność archiwizacji dowolna.
- **Kopia nocna rośnie o artefakty** → przy 2 MB sufitu i kilku dziennie to dziesiątki MB na miesiąc; do przeglądu po
  kwartale, bez retencji na start.

## Migration Plan

Zmiana jest addytywna; wszystko nowe jest wyłączone, dopóki nie ma `AUTOMATIONS_DATABASE_URL`.

1. Sekrety `AUTOMATIONS_DB_PASSWORD` w środowisku `vps`, wpis w `ensure-databases.sh` i `env.required` — baza i rola
   powstają przy wdrożeniu, migracje idą w `lifespan`.
2. Etap A (magazyn i ekrany) wdraża się sam i jest używalny bez runnera: skille i artefakty zapisuje Claude Code przy
   biurku.
3. Etap B (runner, harmonogram, ręczne uruchomienie), potem C (alerty i newsy), potem D (PSV).
4. Wycofanie: usunąć `AUTOMATIONS_DATABASE_URL` — pakiet znika, reguły z kanałem automatyzacji pokazują „pakiet
   nieobecny” na odpaleniu i dalej mówią swoimi pozostałymi kanałami.

Skill `psv-us100` w repozytorium zostaje do pracy przy biurku; wersja serwerowa jest osobnym katalogiem źródłowym,
dopóki obie nie zbiegną się w jedną.

## Open Questions

1. ~~Wyniki sprawdzeń 0.1–0.3~~ **Sprawdzone 8.12.2026 na serwerze (Claude Code 2.1.304 w kontenerze agenta).**
   - 0.1: `claude -p` w pustym katalogu czyta skill z `.claude/skills/` razem z jego plikami, bez dialogu zaufania, na
     loginie subskrypcji (brak `ANTHROPIC_API_KEY`). `--output-format json` daje `result`, `num_turns`, `duration_ms`,
     `permission_denials`; błąd to `is_error: true` z `subtype` (`error_max_turns`), `errors` i kodem wyjścia 1.
     Pułapka: `permissions.allow` z `.claude/settings.json` katalogu jest **pomijane** („workspace has not been
     trusted”) — stąd `--settings` w decyzji 11. Z `--setting-sources project --strict-mcp-config` liczba procesów
     wtyczki Telegrama przez cały bieg została ta sama (tylko agenta). `--bare` odpada: nie czyta logowania OAuth.
   - 0.2: `WebFetch` przez `r.jina.ai` daje tekst artykułu i adresy obrazów z `wp-content/uploads`; PNG pobrany wprost
     z comparic.pl jest zapisywany do pliku w `~/.claude/projects/<katalog>/<sesja>/tool-results/`, a `Read` pokazuje
     go modelowi — odczytał instrument, interwał i wszystkie poziomy z wykresu DAX D1. Zadanie 11.1 czyta więc i obrazy.
     `WebFetch` idzie w tej wersji przez podagenta `web-fetch` (Haiku); bieg próbny: 6 tur, ~32 s.
   - 0.3: `comparic.pl/feed/` z VPS User-Agentem archiwum — 200, ~3,5 s, 20 pozycji (ok. 8 h w ciągu dnia; `?paged=2`
     działa). Artykuł PSV jest w głównym kanale: 8.12 o 05:03 UTC, `dc:creator` „Maksymilian Bączkowski”, kategorie
     m.in. `PSV` i `NASDAQ`. Kanał kategorii `category/indeksy/nasdaq/feed/` ma ostatnie trzy artykuły PSV; kanały
     autora i tagu `psv` przekierowują na HTML. Rozpoznanie: kategoria `PSV` albo tytuł zaczynający się od
     „Strategia PSV”.
2. ~~Czy bieg PSV ma czyścić wszystkie rysunki US100?~~ **Rozstrzygnięte 8.12.2026 przez operatora: nie.** Bieg
   usuwa tylko rysunki poprzedniej analizy PSV, a rysunki operatora zostają. Artefakt niesie w opisie listę
   identyfikatorów rysunków, które bieg narysował (`chart_drawings`: symbol i identyfikatory), więc następny bieg
   czyta je z najnowszego artefaktu kolekcji `psv-us100`, a nie z treści strony. Identyfikator, którego już nie ma (bo
   operator go usunął), jest pomijany bez błędu. Usunięcie i dodanie idą jednym wywołaniem `draw_on_chart`, jak dziś.
3. Dokąd idzie powiadomienie o gotowej analizie: push, Telegram czy oba — to reguła operatora, nie decyzja projektu;
   do ustawienia przy odbiorze etapu D.
