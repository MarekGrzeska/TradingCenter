## Why

Badania strategii dzieją się dziś tylko wtedy, gdy operator siedzi przy biurku i o nie poprosi. Automatyzacje umieją już
ruszyć o porze, czytać internet i zostawić artefakt, ale bieg nie może zapisać strategii ani uruchomić backtestu, nie
ma jak zapytać operatora o kierunek i ma limit tur skrojony pod dziesięciominutową analizę artykułu. Operator chce
nocnego laboratorium: co noc koncepcje, potem strategie z wynikami, a rano pytania, na które odpowiada i tym steruje
następną nocą. Plan: `docs/laboratorium-strategii-plan.html`.

## What Changes

- **Pytania i odpowiedzi operatora** w pakiecie automatyzacji: bieg zostawia pytania z wariantami i odpowiedzią
  domyślną, operator odpowiada, pomija albo dopisuje wskazówkę bez pytania, a następny zakończony powodzeniem bieg tej
  automatyzacji dostaje to raz. Odpowiada się w terminalu, w aplikacji iOS i z Claude Code przy biurku. Rozmowa
  workbencha (model OpenAI) nie dostaje narzędzi pytań: operator 14.12 postawił warunek, że laboratorium prowadzi
  wyłącznie Claude Code, więc grupa 6 z pierwszego planu wypada.
- **Narzędzia badawcze strategii dla biegów**: zapis strategii, uruchomienie backtestu i etykiety, osobne od narzędzi
  rozmowy. Wymagają trwającego biegu, mają budżet na bieg, zawsze liczą koszty i pozwalają zmieniać tylko strategie
  założone przez tę samą automatyzację. Autor i zlecający to `automation`.
- **Zbiór narzędzi biegu** rośnie o narzędzia pytań i narzędzia badawcze; profil z narzędziem badawczym nie może
  zawierać narzędzi sieci.
- **Limit tur na automatyzacji** zamiast jednej wartości dla wszystkich biegów; runner go stosuje.
- **Laboratorium jako dane**: skille `lab-koncepcje` i `lab-backtesty`, dwie automatyzacje (pierwsza z harmonogramu,
  druga uruchamiana regułą alertu końcem pierwszej), reguła push i rejestr badań jako artefakt Markdown. To nie są
  wymagania systemu, tylko przykład, na którym zmiana jest odbierana — jak `psv-us100` w `automations-skills-artifacts`.
- **Pilot bez kodu** przed resztą: sam bieg koncepcji na tym, co już wdrożone, z odpowiedziami przez agenta na serwerze.

Bez `review.md` na tym etapie — powstaje po wdrożeniu, jak w każdej zmianie.

## Capabilities

### New Capabilities

- `automations-questions`: pytania biegu, odpowiedzi i wskazówki operatora, ich dostarczenie następnemu biegowi, role.

### Modified Capabilities

Pięć pierwszych wprowadzają zmiany `automations-skills-artifacts` i `automations-in-the-app`, jeszcze
niezarchiwizowane; ta zmiana MUST być archiwizowana po nich. Dlatego ich delty tylko dodają wymagania.

- `automations-catalogue`: limit tur biegu; narzędzia pytań i narzędzia badawcze w zbiorze, bez łączenia z siecią.
- `claude-agent-automations`: runner stosuje limit tur z odbioru; instrukcja biegu mówi o pytaniach na później.
- `terminal-automations`: panel pytań, pytania przy artefakcie, limit tur w formularzu.
- `ios-automations`: pytania w szczegółach automatyzacji i przy podglądzie artefaktu.
- `strategies-tools`: narzędzia badawcze biegu automatyzacji.
- `strategies-api`: `automation` jako autor rewizji i zlecający uruchomienie.

## Impact

- **Zależność**: `strategy-groups-and-labels` (pochodzenie i etykiety strategii) wdrożona wcześniej.
- `modules/workbench/automations/`: migracja (pytania, wskazówki, `max_turns`), nowy moduł pytań, `catalogue.py`,
  `automations.py`, `runs.py` (odbiór niesie limit tur, koniec biegu zwalnia albo utrwala dostarczenie), `tools.py`,
  `routers/`, `contract.py`.
- `modules/workbench/strategies/`: narzędzia badawcze, `automation` w `Author` i `Requester`, budżety w `config.py`,
  migracja (numer biegu automatyzacji na uruchomieniu). Montaż (`workbench/assembly.py`) podaje pakietowi strategii
  klienta, który potwierdza bieg — pakiety dalej się nie importują.
- `modules/claude-agent`: `runner.py` (limit tur z odbioru), `agent/run/CLAUDE.md`, `skills/lab-koncepcje`,
  `skills/lab-backtesty`.
- Kontrakty automatyzacji i strategii: regeneracja dla terminala i iOS (`contract-sync`).
- `modules/terminal/src/automations`, `src/artifacts`; `modules/ios/src/automations`, `src/artifacts`.
- Prompt agenta (łańcuch `agent`): odpowiedź na pytanie tylko na wyraźną prośbę operatora.
- Koszt: dwa biegi na noc z subskrypcji operatora, backtesty w kolejce silnika po jednym. Biegi z harmonogramu
  wywołują zapytania i obliczenia na zegarze — `db-cost-check` w zadaniach.
- Zasady nośne bez zmian: żadna droga do rachunku, bieg dalej bez powłoki, pakiety rozmawiają przez kontrakt.
