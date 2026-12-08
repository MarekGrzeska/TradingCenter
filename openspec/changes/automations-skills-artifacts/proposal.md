## Why

Powtarzalną pracę badawczą operator uruchamia dziś ręcznie, przy biurku: skill `psv-us100` żyje w repozytorium, działa
tylko w Claude Code na jego komputerze, a wynik — strona HTML — ląduje w `docs/strategie/` i nie widać jej ani w
terminalu, ani w aplikacji iOS. Artykuł „Strategia PSV” wychodzi zwykle między 5 a 8 rano; analiza powinna być gotowa,
zanim operator usiądzie do wykresu, a nie wtedy, gdy wklei link. System ma już wszystkie klocki poza trzema: nie ma
gdzie trzymać wytycznych tak, żeby wykonywał je agent na serwerze, nie ma gdzie trzymać tego, co z pracy powstaje, i
reguła alertu potrafi tylko komuś powiedzieć, a nie coś uruchomić.

## What Changes

- **Nowy pakiet workbencha `automations`** pod `/automations`, z własną bazą `automations` i łańcuchem migracji (klucz
  blokady 8140), montowany tylko gdy ustawiono `AUTOMATIONS_DATABASE_URL`. Trzyma cztery rzeczy:
  - **skille** — wytyczne w formacie skilla Claude Code (`SKILL.md` i pliki tekstowe obok), w niezmiennych rewizjach;
    zapisuje je tylko operator (terminal) i jego Claude Code przy biurku, nigdy agent na serwerze;
  - **automatyzacje** — skill + dane wejściowe + sposób uruchomienia (ręcznie, harmonogram, reguła alertu) + profil
    narzędzi + limit czasu;
  - **biegi** — kolejka i historia: kto uruchomił, którą rewizją skilla, jak się skończyło, co po sobie zostawił;
  - **artefakty** — dokumenty (HTML, Markdown) zapisane w bazie na serwerze, z biegu albo od agenta operatora.
- **Wykonawcą jest Claude Code na serwerze, w osobnym procesie na każdy bieg** (`claude -p` w kontenerze
  `claude-agent`, na subskrypcji): nowy `runner` pobiera bieg z workbencha przez krawędź, rozkłada skill z bazy w
  katalogu biegu, uruchamia sesję z profilem narzędzi tej automatyzacji i zgłasza wynik. Wspólna sesja z Telegrama nie
  jest zajmowana. Powłoki dalej nie ma — to, co skill robił skryptem, staje się narzędziem.
- **Reguła alertu może uruchomić automatyzację** — trzeci kanał obok Telegrama i push, z własnym stanem na odpaleniu,
  pod tym samym czasem martwym i sufitem na godzinę. Pakiet automatyzacji ogłasza zdarzenie
  `automations.run.finished`, więc o gotowym artefakcie (albo nieudanym biegu) operator dowiaduje się zwykłą regułą, z
  linkiem do artefaktu.
- **Archiwum newsów zostaje czujnikiem**: dochodzi źródło `comparic` (główny kanał RSS; kanał autora odpowiada 403),
  news zachowuje autora, a źródła oznaczone do ogłaszania publikują zdarzenie `social.news.arrived`.
- **Artefakty do przeglądania** w terminalu (zakładka „Artifacts”) i w aplikacji iOS (czwarty segment „Archiwów”),
  zawsze jako treść bezwładna: bez skryptów i bez sięgania do sieci.
- **Terminal: zakładka „Automations”** — skille z rewizjami, automatyzacje, biegi, „Uruchom teraz”.
- **Przykład, na którym zmiana jest odbierana**: skill `psv-us100` w wersji serwerowej w bazie; reguła „news z
  `comparic` z tytułem zawierającym »Strategia PSV«” uruchamia automatyzację; bieg czyści i rysuje poziomy na US100 i
  zapisuje stronę analizy jako artefakt; druga reguła wysyła push z linkiem. Składanie strony (styl domu, rysunki ze
  świec) przechodzi ze skryptu `psv.py` do magazynu artefaktów.

Bez `review.md` na tym etapie — powstaje po wdrożeniu, jak w każdej zmianie.

## Capabilities

### New Capabilities

- `automations-skills`: magazyn skilli — rewizje, pliki, kto może zapisać, odczyt przez narzędzia.
- `automations-catalogue`: automatyzacja jako dane — skill, wejście, wyzwalacz, profil narzędzi, limit czasu, harmonogram.
- `automations-runs`: kolejka i historia biegów — odbiór najwyżej raz, limity czasu, biegi zgubione, sufit dzienny,
  zdarzenie `automations.run.finished`.
- `automations-artifacts`: magazyn artefaktów — rodzaje, limity, samowystarczalność, składanie strony ze stylu i rysunków.
- `automations-api`: kontrakt REST i powierzchnia `/automations/mcp`, rekordy wołających, rozdział: operator, agent, runner.
- `claude-agent-automations`: runner w kontenerze agenta — jeden proces Claude Code na bieg, profil narzędzi, brak powłoki.
- `terminal-automations`: zakładki „Automations” i „Artifacts” w terminalu.
- `ios-artifacts`: lista i podgląd artefaktów w aplikacji iOS, link z powiadomienia.

### Modified Capabilities

- `alerts-rules`: reguła może uruchamiać automatyzację zamiast albo obok mówienia komuś.
- `alerts-delivery`: uruchomienie automatyzacji jest stanem odpalenia, jedno odpalenie daje najwyżej jeden bieg.
- `social-data-news-ingest`: news zachowuje autora, gdy feed go podaje.
- `social-data-alerts`: news ze źródła oznaczonego do ogłaszania jest publikowany jako zdarzenie.
- `workbench-process`: pakiet automatyzacji obecny z konfiguracji albo nieobecny.
- `claude-agent-access`: bieg automatyzacji ma własny, węższy zestaw narzędzi niż sesja operatora.

## Impact

- **Workbench**: nowy pakiet `automations/` (jedenasty; wpis w `tests/test_layering.py`), `alembic-automations.ini`,
  `migrations/automations/`, montaż w `workbench/assembly.py`, ustawienia `AUTOMATIONS_*` w `workbench/config.py`.
  `alerts/` — migracja (kanał automatyzacji na regule, stan na odpaleniu), walidacja, doręczenie, kontrakt.
  `social_data/news/` — migracja (autor), źródło `comparic`, publikacja zdarzenia. Montaż podaje pakietowi alertów
  klienta automatyzacji, a pakietowi automatyzacji źródło świec i klienta alertów — jak dziś bramę Telegrama.
- **Kontrakty**: nowy wygenerowany kontrakt automatyzacji dla terminala i iOS; zmienione `RuleIn`/`RuleOut`/`FireOut`
  alertów i `NewsOut` — skill `contract-sync`. Pocket: tylko regeneracja tego, co już bierze.
- **`modules/claude-agent`**: `claude_agent/runner.py`, wpis w crontabie, katalog biegów, `render.py` (profil biegu,
  serwer `tc-automations`, `tc-chart-tools` dla biegów), `agent/` (instrukcja biegu), Dockerfile.
- **Terminal** (`src/automations`, `src/artifacts`, `app/tabs.ts`) i **iOS** (`src/artifacts`, segment w „Archiwach”,
  obsługa linku `tradingcenter://artifacts/<id>`).
- **Deploy**: baza i rola `automations` w `deploy/postgres/ensure-databases.sh`, `AUTOMATIONS_DB_PASSWORD` i
  `AUTOMATIONS_DATABASE_URL` w `deploy/env.required` i w środowisku `vps`. Bez zmian w Terraform i Entra: aplikacja
  agenta jest już wołającym narzędzi, terminal i iOS dostają wpis na liście REST nowego pakietu.
- **Zasady nośne bez zmian**: agent sięga po workbench tylko przez opublikowany kontrakt (MCP przez Caddy), workbench
  nigdy nie woła kontenera agenta; pakiety dalej nie importują się nawzajem.
- **Koszt**: biegi idą z subskrypcji (bez ceny za token), ale dzielą jej limity z rozmową operatora — stąd jeden bieg
  naraz i sufit dzienny. Baza: zegar harmonogramu i odbiór biegów to zapytania na timerze — skill `db-cost-check`.
- **Ryzyka do sprawdzenia przed budową** (design, „Open Questions”): czy sesja `claude -p` w przypiętej wersji czyta
  skille z katalogu biegu i obrazy z sieci bez powłoki; czy `comparic.pl/feed/` odpowiada 200 z adresu serwera.
