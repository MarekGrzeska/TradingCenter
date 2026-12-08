## Why

Automatyzacje i artefakty działają (`automations-skills-artifacts`), ale tylko przy biurku. W telefonie operator widzi
listę artefaktów i nic więcej. Nie usunie próbnego artefaktu, nie znajdzie starszej analizy, nie zobaczy, czy poranny
bieg w ogóle ruszył. Agent w rozmowie nie wie o artefaktach nic, więc na pytanie „co mówiła wczorajsza analiza PSV”
nie umie odpowiedzieć ani pokazać strony. Do tego gotowy plik HTML z dysku (analizy w `docs/strategie/`) da się dziś
zapisać jako artefakt tylko wtedy, gdy model przepisze go przez swój kontekst.

Operator zdecydował 8.12.2026: agent w rozmowie **sam zapisuje automatyzacje**, bez osobnego potwierdzenia. Hamulcem
zostaje dzienny sufit biegów i zamknięty zbiór narzędzi biegu. Po przeglądzie kodu tego samego dnia: agent ma też
zmieniać i usuwać automatyzacje, ale nigdy nie nadpisze ani nie usunie wersji, której nie przeczytał.

## What Changes

- **iOS: usuwanie artefaktu.** Przesunięcie na liście, potwierdzone Face ID. Tworzenia i zmiany artefaktu w aplikacji
  dalej nie ma.
- **Lista artefaktów: szukanie i zawężanie.** Wyszukiwanie w tytule i streszczeniu, filtr kolekcji i automatyzacji,
  kolejność od najnowszego albo od najstarszego. Robi to serwer, więc z tego samego korzysta agent, terminal i iOS.
- **iOS: segment „Automatyzacje”.** Lista automatyzacji z ostatnim biegiem i harmonogramem, a po wejściu biegi z
  powodem zakończenia i ich artefaktami. Uruchomienie z formularzem wejścia i anulowanie biegu w kolejce, oba za
  Face ID. Bez edycji automatyzacji i skilli.
- **Rola „działania operatora” w pakiecie automatyzacji.** Obejmuje usunięcie artefaktu, uruchomienie i anulowanie
  biegu przez REST. Ma ją terminal i aplikacja iOS. Zapis skilli i automatyzacji przez REST zostaje dla terminala.
- **Agent w rozmowie dostaje narzędzia automatyzacji.** Może:
  - szukać i czytać artefakty;
  - czytać skille, automatyzacje, biegi i zbiór narzędzi dozwolonych w biegach;
  - **zakładać, zmieniać i usuwać automatyzacje** i uruchamiać je. Założenie odmawia zajętej nazwy, a zmiana i
    usunięcie wymagają wersji (`updated_at`) przeczytanej wcześniej.

  Narzędzia przychodzą jako funkcje w procesie, z osobnego serwera narzędzi dla rozmowy, jak w YouTube. Zespoły ich
  nie dostają. Nie usuwają artefaktów, skilli ani biegów i nie zapisują skilli. Artefakt rozmowa czyta jako słowa
  strony, porcjami, bo strona w stylu domu to głównie CSS i SVG.
- **Link do artefaktu w odpowiedzi agenta.** Gdy agent pokazuje artefakt, podaje `tradingcenter://artifacts/<id>`.
  Aplikacja iOS pokazuje taki link w rozmowie jako dotykalny i otwiera podgląd artefaktu. Inne linki zostają tekstem.
- **Import pliku jako artefakt.** Skrypt `scripts/artifact_push.py <plik>` i skill przy biurku `artifact-import`.
  Treść pliku idzie do magazynu bez przechodzenia przez kontekst modelu:
  - tytuł bierze się z `<title>`, a rodzaj z rozszerzenia;
  - odnośniki do Google Fonts są usuwane z informacją o tym;
  - każdą inną odmowę magazynu skrypt zwraca bez zmian.

## Capabilities

### New Capabilities

- `agent-automations-tools`: narzędzia automatyzacji i artefaktów w rozmowie agenta — co czyta, co zapisuje, jak
  pokazuje artefakt, czego nie ma.
- `ios-automations`: segment automatyzacji w aplikacji iOS — lista, biegi, uruchomienie i anulowanie za Face ID.
- `automations-artifact-import`: zapis istniejącego pliku jako artefaktu z komputera operatora, bez przepisywania przez
  model.

### Modified Capabilities

Wszystkie trzy są wprowadzane przez zmianę `automations-skills-artifacts`, która nie jest jeszcze zarchiwizowana. Ta
zmiana MUSI być archiwizowana po niej.

- `ios-artifacts`: lista z wyszukiwaniem, filtrami i kolejnością; usuwanie za Face ID (dziś wprost zakazane); link do
  artefaktu w rozmowie otwiera podgląd.
- `automations-artifacts`: usunięcie dostępne z obu ekranów operatora (terminal i iOS), dalej bez narzędzia
  usuwającego; lista artefaktów szukana i zawężana po stronie serwera.
- `automations-api`: czwarta rola — działania operatora; osobna powierzchnia narzędzi dla rozmowy, z zapisem
  automatyzacji.

## Impact

- `modules/workbench/automations/`:
  - `roles.py` i `config.py`: nowa lista `AUTOMATIONS_OPERATOR_ACTION_APPLICATION_IDS`;
  - `routers/`: trasa usuwania, uruchamiania i anulowania przyjmuje tę rolę;
  - `artifacts.py`: `listing` z `q`, `automation` i kierunkiem;
  - nowy serwer narzędzi dla rozmowy obok `tools.py`.
- `modules/workbench/workbench/app.py`: `ConversationLocalTools("automations", …)` w źródłach rozmowy, tylko gdy
  pakiet jest zamontowany.
- `deploy/docker-compose.yml`: nowa zmienna z identyfikatorami terminala i iOS.
- Kontrakt REST automatyzacji (nowe parametry listy): regeneracja kontraktów terminala i iOS (`contract-sync`).
- `modules/ios`:
  - `src/artifacts/`: wyszukiwanie, filtry, usuwanie;
  - nowy `src/automations/`;
  - `src/agent/markdown.ts`: link do artefaktu;
  - `accounts/guard.ts` używany do Face ID.
- `modules/terminal`: lista artefaktów korzysta z wyszukiwania (bez nowych wymagań terminala).
- `scripts/artifact_push.py` i `.claude/skills/artifact-import/`.
- Prompt agenta (migracja w łańcuchu `agent`, jak przy narzędziach rysunków): kiedy szukać artefaktu i jak go pokazać.
- Baza: wyszukiwanie po tytule i streszczeniu na żądanie, nie na zegarze — `db-cost-check` w zadaniach.
