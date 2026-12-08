Etapy A–D wdrażają się osobno i w tej kolejności; każdy zostawia produkcję działającą. Etap 0 rozstrzyga, zanim
powstanie kod, od którego zależy.

## 0. Sprawdzenia przed budową

- [ ] 0.1 Na serwerze, w kontenerze agenta: `claude -p` w pustym katalogu z `.claude/skills/<nazwa>/SKILL.md`, własnym `settings.json` i `.mcp.json` — czy czyta skill, czy nie pyta o zaufanie do katalogu, czy `--output-format json` daje tekst końcowy i błąd; zapisać wynik w design („Open Questions” 1)
- [ ] 0.2 Tamże: `WebFetch` artykułu przez `r.jina.ai` i pliku PNG z `wp-content/uploads` — czy model dostaje obraz do obejrzenia (`Read` zapisanego pliku); wynik decyduje o zadaniu 11.1
- [ ] 0.3 Z serwera: `comparic.pl/feed/` User-Agentem archiwum newsów — kod odpowiedzi; przez jeden poranek sprawdzić, że artykuł „Strategia PSV” pojawia się w głównym kanale i jak feed zapisuje autora
- [x] 0.4 Decyzja operatora: „Open Questions” 2 — bieg usuwa tylko rysunki poprzedniej analizy PSV (8.12.2026)

## 1. Etap A — pakiet `automations`: szkielet

- [ ] 1.1 Pakiet `modules/workbench/automations/` (config, app, runtime, caller_access, contract, openapi), wpis w `tests/test_layering.py`, test kolizji tras
- [ ] 1.2 `alembic-automations.ini`, `migrations/automations/0001`: `skills`, `skill_revisions`, `skill_files`, `automations`, `runs`, `artifacts`, `artifact_bodies`; klucz blokady 8140 w `lifespan`
- [ ] 1.3 Ustawienia `AUTOMATIONS_*` w `workbench/config.py` i `.env.example`; montaż warunkowy w `workbench/assembly.py`; log startu nazywa brak pakietu
- [ ] 1.4 Trzy role wołających (`REST`, `WRITER`, `RUNNER`) sprawdzane w pakiecie; test, że aplikacja agenta nie zapisze skilla, a aplikacja spoza runnera nie odbierze biegu
- [ ] 1.5 `scripts/dev.py`: baza i rola `automations` lokalnie; `deploy/postgres/ensure-databases.sh`, `deploy/env.required`, `assemble_env.py`, `fill-github-environment.sh`

## 2. Etap A — skille

- [ ] 2.1 Magazyn: rewizje dopisywane, zapis bez zmiany nie tworzy rewizji, granice plików (UTF-8, 256 kB, 2 MB, ścieżka w katalogu) — testy jednostkowe walidacji, jeden test `db` zapisu
- [ ] 2.2 REST: lista, odczyt rewizji, zapis, usunięcie z odmową przy używającej automatyzacji
- [ ] 2.3 Narzędzia `list_skills`, `read_skill`, `save_skill` na `/automations/mcp`; autor `agent` z narzędzia, `operator` z REST
- [ ] 2.4 `scripts/skill_push.py <katalog>`: wgrywa katalog skilla przez `save_skill` tokenem z `mcp_token.py`; pomija pliki nietekstowe z ostrzeżeniem

## 3. Etap A — artefakty

- [ ] 3.1 Magazyn: zapis dopisujący, lista bez treści (osobna tabela), limit 2 MB, sufit artefaktów na bieg, pole `chart_drawings` (symbol, identyfikatory) w opisie
- [ ] 3.2 Kontrola samowystarczalności HTML (skrypt, atrybuty zdarzeń, `javascript:`, ramka, formularz, zasoby z sieci) — parser, nie wyrażenia regularne; tabela przypadków jako test jednostkowy
- [ ] 3.3 REST: lista z filtrem kolekcji i stronicowaniem, treść jako dane, usunięcie; narzędzia `list_artifacts`, `read_artifact`, `save_artifact` (bez biegu: tylko piszący)
- [ ] 3.4 Skill `db-cost-check` dla listy artefaktów i biegów (indeksy pod sortowanie po czasie i filtr kolekcji)

## 4. Etap A — terminal i iOS: artefakty

- [ ] 4.1 `contract-sync`: nowy wygenerowany kontrakt automatyzacji dla terminala i iOS; pakiet w `contract:check`
- [ ] 4.2 Terminal: zakładka „Artifacts” (grupa Data) — lista, filtr, podgląd w ramce `sandbox` z `srcdoc` i polityką treści, adres z identyfikatorem, usunięcie; trzy testy widoku plus test, że ramka nie ma `allow-scripts` ani `allow-same-origin`
- [ ] 4.3 iOS: segment „Artefakty” w „Archiwach”, podgląd `WebView` (JavaScript wyłączony, bez plików, odnośniki do Safari), Markdown istniejącym komponentem
- [ ] 4.4 iOS: obsługa `tradingcenter://artifacts/<id>`; test trasowania linku
- [ ] 4.5 Wdrożenie etapu A; `deploy-watch`; z biurka zapisać jeden artefakt narzędziem i otworzyć go w terminalu i w aplikacji (build Release)

## 5. Etap B — automatyzacje i biegi w workbenchu

- [ ] 5.1 Automatyzacja: zapis z walidacją (skill istnieje, narzędzia z zamkniętego zbioru, schemat wejścia, harmonogram); katalog `GET /catalog`
- [ ] 5.2 Biegi: utworzenie z kluczem źródła (jeden bieg na klucz), sufit dzienny, anulowanie; stany jako funkcja czysta z tabelą przejść
- [ ] 5.3 Odbiór najwyżej raz (`FOR UPDATE SKIP LOCKED` w instrukcji, która oznacza `running`) i zakończenie; test `db` dwóch odbiorów naraz
- [ ] 5.4 Zegar pakietu: harmonogram (pora najwyżej raz, odrabianie do 60 min), wygaszanie `queued`, wymiatanie `running` → `lost`; `db-cost-check` zegara
- [ ] 5.5 Narzędzia `list_automations`, `save_automation`, `run_automation`, `list_runs`, `read_run`, `claim_run`, `finish_run`; `save_artifact` z biegiem (tylko runner, bieg `running`)
- [ ] 5.6 Trasa stanu: ostatni odbiór, kolejka, sufit, podłączenia

## 6. Etap B — runner w `modules/claude-agent`

- [ ] 6.1 `claude_agent/runner.py`: decyzje jako funkcje czyste (odbierać czy nie, wynik procesu → zgłoszenie, zaległe zgłoszenie przed nowym odbiorem), CLI `tick`; blokada pliku
- [ ] 6.2 Katalog biegu: rozłożenie rewizji skilla, `CLAUDE.md` biegu z obrazu, `settings.json` i `.mcp.json` wyrenderowane z profilu (`render.py`), w tym `tc-automations` i `tc-chart-tools`
- [ ] 6.3 Zamknięty zbiór zakazów niezależny od profilu; test, że przełączniki `AGENT_ACCOUNT_WRITES` nie zmieniają profilu biegu
- [ ] 6.4 Uruchomienie `claude -p`, limit czasu, `zero_api`, odczyt wyniku JSON, rozpoznanie błędu logowania
- [ ] 6.5 Wpis w crontabie (`checkin.crontab`), sprzątanie katalogów biegów po tygodniu, Dockerfile; testy entrypointu
- [ ] 6.6 `agent/CLAUDE.md` stałej sesji: wzmianka o automatyzacjach i narzędziach odczytu `tc-automations`; README modułu

## 7. Etap B — terminal: automatyzacje

- [ ] 7.1 Zakładka „Automations” (grupa Trading): automatyzacje, skille z rewizjami i edytorem tekstu, biegi, stan runnera
- [ ] 7.2 Formularz automatyzacji i „Uruchom teraz” z wejściem ze schematu; odmowy przy polach
- [ ] 7.3 Wdrożenie etapu B; skill próbny „zapisz artefakt z bieżącą ceną US100” uruchomiony ręcznie i z harmonogramu na serwerze

## 8. Etap C — alerty uruchamiają i słuchają

- [ ] 8.1 `alerts`: migracja — `automation`, `automation_input` na regule, `automation_state`, `automation_run_id`, powód na odpaleniu; ograniczenie „mówi albo uruchamia”
- [ ] 8.2 Walidacja zapisu: automatyzacja istnieje, przepis wypełnia wymagane pola, miejsca istnieją w źródle, zakaz pętli dla `automations.run.finished`, pakiet nieobecny
- [ ] 8.3 Doręczenie: zgłoszenie biegu z kluczem odpalenia, stan niezależny od Telegrama i push, czas martwy i sufit, reguła jednorazowa
- [ ] 8.4 Montaż: klient automatyzacji dla alertów (`workbench/…_client.py` po `ASGITransport`), trasa uruchomienia przyjmowana tylko z procesu
- [ ] 8.5 `automations`: ogłoszenie i publikacja `automations.run.finished` wymiataniem ze znacznikiem; treść z linkami
- [ ] 8.6 Kontrakt alertów (`RuleIn`, `RuleOut`, `FireOut`), narzędzia alertów (`create`/`replace` przyjmują automatyzację; szkic ze zdania jej nie ustawia), `contract-sync`
- [ ] 8.7 Terminal „Alerts”: pole automatyzacji i przepis w formularzu, znaczek w wierszu, stan uruchomienia w historii; iOS: tylko odczyt stanu w istniejącym widoku
- [ ] 8.8 Push: link do artefaktu z atrybutów zdarzenia w ładunku powiadomienia

## 9. Etap C — newsy jako czujnik

- [ ] 9.1 `social_data/news`: migracja `author`, odczyt `dc:creator` i `author` z feedu, `NewsOut.author`; `contract-sync`
- [ ] 9.2 `NewsSource.announce`; źródło `comparic` z flagą; wpis w `docs/zrodla-newsow.html`
- [ ] 9.3 Publikacja `social.news.arrived` (ogłoszenie typu, znacznik po przyjęciu, okno publikacji, brak pakietu alertów); `db-cost-check` zapytania o nieogłoszone
- [ ] 9.4 Wdrożenie etapu C; reguła próbna na `social.news.arrived` z push — potwierdzić zdarzenie z porannego artykułu

## 10. Etap D — składanie strony w magazynie

- [ ] 10.1 Styl `house` w pakiecie (CSS z `docs/style-template.html`, czcionki systemowe); składanie ciała ze stylem
- [ ] 10.2 Rysunek SVG ze świec i poziomów jako funkcja czysta (przeniesienie `psv.py svg`); test na pliku wzorcowym
- [ ] 10.3 `CandleSource` z montażu nad archiwum świec; świeca dnia w budowie złożona z H1 jak w skrypcie
- [ ] 10.4 `save_artifact` z `body_html`, `style`, `figures`: znaczniki, odmowy, poziomy poza zakresem w odpowiedzi

## 11. Etap D — skill i automatyzacja PSV

- [ ] 11.1 Skill `psv-us100` w wersji serwerowej (osobny katalog źródłowy): artykuł przez `WebFetch`, poziomy z tekstu i — zależnie od 0.2 — z obrazów, baza z `get_candles`, rysunki przez `draw_on_chart`, strona przez `save_artifact`; wzorcowa analiza i słownik pojęć jako pliki skilla
- [ ] 11.2 Usuwanie tylko poprzedniej analizy: skill czyta `chart_drawings` najnowszego artefaktu kolekcji `psv-us100`, usuwa te identyfikatory, które jeszcze istnieją, rysuje nowe i zapisuje ich identyfikatory w nowym artefakcie; test na wykresie z rysunkiem operatora obok
- [ ] 11.3 Automatyzacja „PSV US100”: wejście `{url, title}`, profil narzędzi, limit 20 min, opóźnienie do 120 min
- [ ] 11.4 Reguły operatora: `social.news.arrived` (`source` = `comparic`, tytuł zawiera „Strategia PSV”) → automatyzacja; `automations.run.finished` → push z linkiem
- [ ] 11.5 Odbiór: trzy kolejne poranki — bieg ruszył bez operatora, rysunki są na wykresie, artefakt otwiera się w terminalu i w aplikacji z powiadomienia; porównanie poziomów z analizą zrobioną przy biurku

## 12. Zamknięcie

- [ ] 12.1 README pakietu `automations`, README workbencha (jedenaście pakietów), `modules/claude-agent/README.md`, README alertów (reguła uruchamia)
- [ ] 12.2 `CLAUDE.md`: wiersz workbencha, klucz blokady 8140, `AUTOMATIONS_DATABASE_URL`, pułapka „bieg bez runnera wygasa” — w granicach sufitu pliku
- [ ] 12.3 `scripts/claude-mcp.sh`: serwer `tc-automations` dla Claude Code przy biurku
- [ ] 12.4 `openspec validate automations-skills-artifacts --strict`; `review.md` według szablonu; archiwizacja ze `scripts/trim-openspec-archive.sh`
