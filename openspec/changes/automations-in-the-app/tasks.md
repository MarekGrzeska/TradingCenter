## 1. Pakiet: wyszukiwanie i czwarta rola

- [x] 1.1 `artifacts.listing` z `q` (escapowane `%`, `_`, `\`; tytuł i streszczenie), `automation` i kierunkiem; stronicowanie kluczem w obie strony; testy jednostkowe zapytania i jeden `db` na obu kierunkach
- [x] 1.2 `db-cost-check`: wyszukiwanie bez trafień przy 50 tys. artefaktów (kontener z danymi syntetycznymi); wynik w opisie PR
- [x] 1.3 Parametry listy w trasie REST i w narzędziu `list_artifacts` pod `/automations/mcp`
- [x] 1.4 `AUTOMATIONS_OPERATOR_ACTION_APPLICATION_IDS` w `config.py`, `.env.example`, `docker-compose.yml`; trasy usunięcia artefaktu, uruchomienia i anulowania przyjmują piszącego albo działania operatora; test: iOS usuwa, a zapisu automatyzacji nie dostaje
- [x] 1.5 `contract-sync`: kontrakty automatyzacji terminala i iOS

## 2. Pakiet: narzędzia dla rozmowy

- [x] 2.1 Ciała narzędzi wydzielone do funkcji pakietu; `tools.register` (operator) i `register_for_conversation` (rozmowa) różnią się tylko listą i sprawdzaniem roli
- [x] 2.2 `app.state.conversation_mcp_server`, niezamontowany; test listy jego narzędzi: bez usuwania, zapisu skilla i narzędzi runnera
- [x] 2.3 Narzędzie zbioru narzędzi dozwolonych w biegach (katalog z `catalogue.py`) na obu serwerach
- [x] 2.4 Montaż: `ConversationLocalTools("automations", …)` w źródłach rozmowy przy zamontowanym pakiecie, nie w zespołach; test warstw i kolizji nazw narzędzi
- [x] 2.5 Migracja promptu agenta (łańcuch `agent`): kiedy szukać artefaktu, link `tradingcenter://artifacts/<id>`, automatyzacja tylko na prośbę i z powiedzeniem, co zapisano
- [x] 2.6 Test na serwerze rozmowy: zapis automatyzacji z narzędziem spoza zbioru odrzucony z nazwą; uruchomienie ma źródło `operator` i liczy się do sufitu

- [x] 2.7 Po przeglądzie: `create_automation`, `update_automation`, `delete_automation` z wersją `updated_at` zamiast `save_automation` w rozmowie; testy zajętej nazwy i nieaktualnej wersji
- [x] 2.8 Po przeglądzie: `read_artifact` rozmowy zwraca słowa strony porcjami (`automations/text.py`); test na stronie ze stylem i SVG
- [x] 2.9 Po przeglądzie: wyszukiwanie po słowach (każde musi wystąpić), prompt v12 zgodny z narzędziami

## 3. Import pliku

- [x] 3.1 `scripts/artifact_push.py`: rozszerzenia, tytuł z `<title>`/`# `, kolekcja domyślna `import`, wycinanie Google Fonts z wypisaniem, odmowy magazynu z miejscem; testy w `scripts/tests`
- [x] 3.2 Skill `.claude/skills/artifact-import/SKILL.md`: uruchom skrypt, nie czytaj pliku, podaj link
- [ ] 3.3 Próba: `docs/strategie/analiza-us100-psv-2026-12-07.html` jako artefakt na produkcji

## 4. iOS

- [x] 4.1 `guard.ts` do `src/access/`; konto bez zmian zachowania
- [x] 4.2 Artefakty: pole wyszukiwania, filtr kolekcji i automatyzacji, kolejność; zapytania do pakietu
- [x] 4.3 Artefakty: przesunięcie → „Usuń” → Face ID → DELETE; testy: sukces, odmowa biometrii bez żądania, odmowa pakietu
- [x] 4.4 Segment „Automatyzacje”: lista z ostatnim biegiem, brak pakietu, odświeżanie
- [x] 4.5 Szczegóły: pola wejścia, biegi z artefaktami (dotknięcie → podgląd); uruchomienie z formularzem i anulowanie `queued` za Face ID; odmowa z powodem
- [x] 4.6 `markdown.ts`: element `link` tylko dla `tradingcenter://artifacts/<id>`; dotknięcie przez `parsePushLink`; inne adresy tekstem
- [ ] 4.7 Build Release na iPhone operatora

- [x] 4.8 Po przeglądzie: link w pogrubieniu i kodzie, odświeżenie wszystkich filtrów po usunięciu, limit 200 znaków, podgląd artefaktu biegu w oknie szczegółów, informacja o uciętej stronie

## 5. Terminal

- [x] 5.1 Lista artefaktów korzysta z wyszukiwania i filtra automatyzacji pakietu (pole nad listą); testy jak dotąd
- [x] 5.2 Po przeglądzie: `tradingcenter://artifacts/<id>` w rozmowie terminala prowadzi do zakładki artefaktów; limit 200 znaków w polu szukania

## 6. Odbiór i zamknięcie

- [ ] 6.1 Na produkcji: agent w rozmowie znajduje analizę PSV, podaje link, link otwiera podgląd w iOS
- [ ] 6.2 Na produkcji: agent zakłada próbną automatyzację na prośbę; widać ją w iOS; uruchomienie z iOS za Face ID; usunięcie artefaktu z iOS
- [ ] 6.3 READMEs (`modules/workbench/README.md`, `modules/ios/README.md`), CLAUDE.md jeśli trzeba; `review.md`; archiwizacja po `automations-skills-artifacts`
