## Context

Motywacja w proposal.md. Stan, od którego zależy podejście:

- Pakiet `automations` ma dwa rodzaje drzwi.
  - **REST**: rekord wołających (terminal i iOS), a zapis, usunięcie, uruchomienie i anulowanie wymagają roli piszącego
    (terminal oraz Claude Code przy biurku).
  - **`/automations/mcp`**: sprawdza role w każdym narzędziu przez `require_in_tool`, czytając nagłówek tożsamości z
    żądania HTTP.
- Rozmowa (`agent`) dostaje narzędzia pakietów jako funkcje: `ConversationLocalTools` nad serwerem FastMCP pakietu,
  bez żądania HTTP. Wywołanie z rozmowy nie ma więc nagłówka i na serwerze `require_in_tool` je odrzuci.
- YouTube ma już dwa serwery: `local_mcp_server` dla modeli w procesie i osobny montowany pod `/mcp` dla operatora.
- Aplikacja iOS ma biometrię w `src/accounts/guard.ts` (dwa zapisy konta za Face ID) i parser linków push w
  `src/push/links.ts`. Markdown rozmowy (`src/agent/markdown.ts`) świadomie nie ma linków.
- Pliki w `docs/` ładują Google Fonts przez `<link>`, a magazyn odmawia każdego `<link>`.

## Goals / Non-Goals

**Goals:**
- Rozmowa pisze automatyzacje bez zmiany tego, co wolno z sieci pod `/automations/mcp`.
- iOS dostaje trzy zapisy (usuń artefakt, uruchom, anuluj), a nie rolę piszącego.
- Import pliku nie kosztuje tokenów proporcjonalnie do jego rozmiaru.

**Non-Goals:**
- Edycja automatyzacji i skilli w iOS.
- Sortowanie po tytule.
- Wyszukiwanie w treści artefaktów.
- Import z telefonu.
- Dotykalne linki inne niż do artefaktu.

## Decisions

### 1. Osobny serwer narzędzi dla rozmowy, a nie wyjątek w `require_in_tool`

Pakiet buduje `app.state.conversation_mcp_server`, jak YouTube swój `local_mcp_server`. Rejestruje na nim podzbiór
narzędzi z `agent-automations-tools`. Zapisy i uruchomienie wołają tę samą logikę co narzędzia operatora, ale bez
sprawdzania roli. Serwer nie jest nigdzie montowany, więc nie da się do niego dojść z sieci. Montaż dodaje
`ConversationLocalTools("automations", …)` do źródeł rozmowy tylko przy zamontowanym pakiecie i nie dodaje go do
zespołów.

Rozważone i odrzucone: „brak nagłówka = rozmowa” w `require_in_tool`. To samo zachodzi dla każdego wywołania bez
tożsamości, więc błąd w rekordzie wołających po cichu oddałby zapis. Osobny serwer wyznacza granicę przez to, co jest
zamontowane, a nie przez nagłówek.

Ciało każdego narzędzia jest wydzielone do funkcji pakietu (np. `save_automation(ctx, name, automation)`). Dwa
rejestratory różnią się tylko listą narzędzi i sprawdzaniem roli, więc opisy i odmowy są jedne.

Na serwerze rozmowy lista i szczegóły biegów nazywają się `list_automation_runs` i `read_automation_run`. Narzędzia
zespołów już ogłaszają `list_runs` i `read_run`, a nazwę ogłoszoną przez dwa źródła rejestr rozmowy oddaje pierwszemu
(`tests/test_tool_names.py`). Pod `/automations/mcp` nazwy zostają bez zmian, bo używa ich runner i Claude Code przy biurku.

### 2. Czwarta rola: działania operatora

Nowa lista: `AUTOMATIONS_OPERATOR_ACTION_APPLICATION_IDS` = terminal i iOS. Trasy usunięcia artefaktu, uruchomienia
i anulowania przyjmują rolę piszącego **albo** działań operatora. Zapis skilla i automatyzacji przez REST dalej
wymaga roli piszącego. Pusta lista na serwerze oznacza, że nikt spoza listy piszących nie robi tych trzech rzeczy:
fail-closed.

Rozważone i odrzucone: dopisanie iOS do piszących. Dałoby telefonowi zapis automatyzacji przez REST, czyli coś, czego
operator nie chciał w aplikacji.

### 3. Wyszukiwanie: `ILIKE` na tytule i streszczeniu, bez indeksu

`listing(conn, q=, collection=, automation=, direction=, before/after=)`. Parametr `q` dzieli się na słowa (najwyżej
osiem). Każde przechodzi przez escapowanie `%`, `_` i `\` i daje osobny warunek
`(a.title || ' ' || a.summary) ILIKE '%' || $słowo || '%'`, więc „PSV 8 grudnia” znajduje „PSV US100 — 8 grudnia”.
Jeden `ILIKE` na połączonych kolumnach zmierzono jako trzy razy szybszy od dwóch, po jednym na kolumnę. Automatyzacja jest filtrowana przez
`runs.automation_name` w istniejącym złączeniu. Kierunek „od najstarszego” to stronicowanie kluczem `a.id > $after
ORDER BY a.id`.

Koszt: tylko na żądanie (ekran, narzędzie), nigdy na zegarze. Dziś to kilka artefaktów dziennie. Przy 50 tys. wierszy
wyszukiwanie bez trafień przegląda tabelę opisów bez treści (treść leży w `artifact_bodies`). Klasa C3, ale na żądanie
i z `LIMIT`. Zmierzone 8.12.2026 na 50 tys. syntetycznych artefaktów: wyszukiwanie bez trafień ok. 210 ms, z trafieniem
i po automatyzacji ≤ 1,5 ms. Indeks `pg_trgm` dopiero, gdy pomiar pokaże potrzebę, bo to rozszerzenie, którego
produkcja dziś nie ma.

### 4. iOS: Face ID ze wspólnego miejsca

`guard.ts` przechodzi z `accounts/` do `src/access/` i obsługuje konto, artefakty i automatyzacje. Biometria zawsze
idzie przed `fetch`; odmowa kończy się bez sieci. Usunięcie artefaktu jest gestem przesunięcia z jedną akcją „Usuń”.
Uruchomienie ma formularz z pól `inputs` automatyzacji (typ `string`/`number`/`integer`/`boolean`, wymagane, domyślne).

Segment „Automatyzacje” stoi w zakładce „Automatyka” (dawniej „Sygnały”) obok alertów, strategii i zespołów, a nie w
nowej zakładce: pasek jest pełny, a to wszystko działa w imieniu operatora. Trasa zostaje `signals`, bo na nią
wskazują linki z powiadomień. Podgląd artefaktu otwiera się w szczegółach automatyzacji, tym samym komponentem co w
„Archiwach”.

### 5. Link w rozmowie: jeden rodzaj, parsowany jak push

`markdown.ts` dostaje element wiersza `link` tylko dla dokładnego dopasowania `tradingcenter://artifacts/<cyfry>`.
Nawigacja idzie przez `parsePushLink`, tę samą co powiadomienie. Inne adresy zostają tekstem: rozmowa czyta treści od
obcych (artykuły, posty), a dotykalny dowolny adres byłby drogą, żeby obcy tekst wysłał operatora na zewnątrz.

### 6. Prompt agenta mówi, kiedy szukać artefaktu i jak go podać

Migracja w łańcuchu `agent` dopisuje akapit do promptu systemowego, jak przy narzędziach rysunków i handlu:
- pytanie o analizę albo wynik automatyzacji → najpierw szukaj w artefaktach;
- pokazując artefakt, podaj `tradingcenter://artifacts/<id>`;
- zakładając automatyzację, sprawdź skill i zbiór narzędzi biegu, a po zapisie powiedz, co zapisano.

### 7. Import: skrypt obok `skill_push.py`, a skill przy biurku tylko go woła

`scripts/artifact_push.py <plik> [--title] [--collection] [--summary]` bierze adres i token z rejestracji
`tc-automations` w `~/.claude.json` (te same funkcje co `skill_push.py`) i woła `save_artifact`. Przed wysłaniem:
- odmawia rozszerzeń innych niż `.html`/`.htm`/`.md`;
- wycina `<link>` do `fonts.googleapis.com`/`fonts.gstatic.com` i `@import` Google Fonts i wypisuje, co wyciął;
- tytuł bierze z `<title>` albo z pierwszego `# `.

Skill `.claude/skills/artifact-import/SKILL.md` każe uruchomić skrypt i **nie czytać pliku**. Model widzi tylko wynik:
identyfikator, link albo odmowy z miejscem.

Rozważone i odrzucone: nowe narzędzie MCP przyjmujące ścieżkę. Serwer nie widzi plików operatora, a narzędzie
przyjmujące treść już jest (`save_artifact`). Problemem był koszt przejścia przez kontekst, nie brak narzędzia.

### 8. Zapisy automatyzacji z rozmowy: trzy narzędzia i wersja

Rozmowa nie dostaje `save_automation`, które tworzy albo zastępuje po nazwie. Dostaje `create_automation`, które
odmawia zajętej nazwy, oraz `update_automation` i `delete_automation`, które biorą `updated_at` przeczytane z
`list_automations` albo z poprzedniego zapisu. `automations.save(..., expect=)` i `automations.delete(..., expect=)`
sprawdzają wersję pod blokadą wiersza (`FOR UPDATE`) w tej samej transakcji co zapis. Inna wersja oznacza odmowę z
prośbą o ponowny odczyt. Pod `/automations/mcp` `save_automation` zostaje bez zmian dla Claude Code przy biurku.

Rozważone i odrzucone: zakaz zmiany istniejącej automatyzacji z rozmowy. Operator chce pełnej elastyczności agenta;
problemem było nadpisanie wersji, której agent nie widział, a nie sama zmiana.

### 9. Artefakt w rozmowie to słowa strony, porcjami

`read_artifact` rozmowy zwraca opis i tekst bez znaczników, stylów, skryptów i SVG (`automations/text.py`), po
12 000 znaków od `offset`, z `next_offset` i `total_chars`. Strona w stylu domu ma 80 KB, głównie CSS i SVG; cała
treść weszłaby do kontekstu każdej kolejnej rundy tury, a strona bliska 2 MB przepełniłaby kontekst. Narzędzie
operatora pod `/automations/mcp` dalej zwraca całą treść.

## Risks / Trade-offs

- **Agent zakłada, zmienia albo usuwa automatyzacje, o które operator nie prosił wprost** → prompt każe pisać tylko na
  prośbę i mówić, co zapisano albo usunięto. Zmiana i usunięcie trafiają tylko w wersję, którą agent przeczytał.
  Każdy bieg ma limit czasu, dzienny sufit i zamknięty profil narzędzi. Automatyzację widać w terminalu i iOS i można
  ją wyłączyć. Usunięcie automatyzacji nie usuwa jej biegów ani artefaktów. Decyzja operatora z 8.12 to zapis bez
  potwierdzenia.
- **Usunięcie z telefonu jest nieodwracalne** → Face ID przed każdym usunięciem, jedna akcja na wiersz. Kopia nocna
  bazy zostaje drogą powrotu.
- **Wyszukiwanie przegląda tabelę opisów** → na żądanie i z `LIMIT`; `pg_trgm`, gdy pomiar pokaże potrzebę.
- **Zmiana zależy od niezarchiwizowanej `automations-skills-artifacts`** (MODIFIED na jej wymaganiach) → archiwizacja
  w tej kolejności, zapisana w proposal.

## Migration Plan

1. Pakiet: nowa lista ról w `config.py`, `.env.example` i `docker-compose.yml`
   (`${TERMINAL_APPLICATION_ID:?},${IOS_APPLICATION_ID:-…}`). Bez sekretu, więc bez `env.required`.
2. Kontrakt REST (parametry listy) → `contract-sync`. Terminal i iOS w tym samym PR.
3. Serwer rozmowy i migracja promptu wdrażają się same; przy braku pakietu rozmowa nie ma tych narzędzi.
4. iOS: build Release na urządzenie operatora.
5. Wycofanie: pusta lista działań operatora zabiera telefonowi trzy zapisy. Bez pakietu rozmowa traci narzędzia.
