## 1. Pilot koncepcji (bez kodu, przed resztą)

- [x] 1.1 Zasiew rejestru badań z `docs/strategie/` i dotychczasowych list odrzuconych kierunków: hipotezy ze stanem, braki danych (`D-…`), ograniczenia aplikacji (`A-…`); zapis jako artefakt Markdown w kolekcji `laboratorium-rejestr`
- [x] 1.2 Skill `modules/claude-agent/skills/lab-koncepcje`: źródła, rejestr, format artefaktu „Koncepcje”, wykonalność każdej koncepcji, plan testu przed testem, odczyt notatki operatora z kolekcji `laboratorium-sterowanie`; wysyłka `scripts/skill_push.py`
- [x] 1.3 Automatyzacja `lab-koncepcje` z harmonogramem 00:30 (wtorek–sobota) i profilem bez narzędzi zapisu; reguła alertu: koniec biegu → push z linkiem
- [ ] 1.4 Tydzień pilota: zmierzyć tury, czas i zużycie limitów subskrypcji na bieg; operator ocenia koncepcje i zatwierdza progi klasyfikacji do skilla backtestów
- [x] 1.5 Stan zbierania `OIL_CRUDE` (`unknown`) wyjaśniony albo zgłoszony osobno

## 2. Pakiet automatyzacji: pytania i wskazówki

- [x] 2.1 Migracja `0004`: pytania, wskazówki, znacznik dostarczenia z numerem biegu i utrwaleniem; `max_turns` na automatyzacji z wartością 80 dla istniejących
- [x] 2.2 Reguły jako funkcje czyste z testami jednostkowymi: kształt pytania, sufit na bieg, stany, wygaśnięcie liczone z daty, kiedy odpowiedź wolno zmienić
- [x] 2.3 Zapis pytań, odpowiedź, pominięcie, wskazówka, odczyt dla biegu z oznaczeniem; koniec biegu utrwala albo zwalnia oznaczenie; usunięcie automatyzacji wycofuje otwarte pytania; testy `db`: odczyt dwa razy w biegu, bieg nieudany zwalnia, inna automatyzacja nie dostaje
- [x] 2.4 `db-cost-check`: lista automatyzacji z liczbą otwartych pytań i odczyt dla biegu; wynik w opisie PR
- [x] 2.5 Narzędzia `leave_questions` i `read_operator_input` (runner, trwający bieg, narzędzie w profilu), `list_questions` (odczyt), odpowiedź i wskazówka dla piszących; test ról: runner nie odpowiada
- [x] 2.6 Trasy REST: lista pytań z filtrami, odpowiedź, pominięcie, wskazówka (rola działań operatora); `contract.py`; liczba otwartych pytań na liście automatyzacji
- [x] 2.7 Ustawienia: sufit pytań na bieg, okres ważności; `.env.example`, `deploy/docker-compose.yml`

## 3. Katalog i limit tur

- [x] 3.1 `catalogue.py`: narzędzia pytań i trzy narzędzia badawcze strategii w zbiorze; `check` odrzuca profil łączący narzędzie badawcze z `WebFetch` albo `WebSearch`; testy jednostkowe
- [x] 3.2 `max_turns` w automatyzacji (1–400, domyślnie 80), w kontrakcie i w odbiorze biegu

## 4. Pakiet strategii: narzędzia badawcze

- [x] 4.1 `automation` w `Author` i `Requester`; migracja: numer biegu automatyzacji na rewizji i na uruchomieniu
- [x] 4.2 Montaż podaje pakietowi strategii klienta potwierdzającego bieg (trwa, nazwa automatyzacji, profil); bez pakietu automatyzacji narzędzia badawcze nie są publikowane; `tests/test_layering.py` dalej zielony
- [x] 4.3 `automation_save_strategy`, `automation_run_backtest`, `automation_label_strategy`: pochodzenie i etykiety przy założeniu, tylko strategie tej samej automatyzacji, budżety z ustawień, bez parametru kosztów, odmowa `demo` i `live`
- [x] 4.4 Testy ścieżki zapisu: cudza strategia, budżet przekroczony, bieg zakończony, narzędzie poza profilem, brak w rejestrze rozmowy i zespołów
- [x] 4.5 Budżety w `config.py` i `.env.example`; sufit znaków powierzchni narzędzi pakietu
- [x] 4.6 `contract-sync`: kontrakty automatyzacji i strategii dla terminala i iOS; terminal nazywa zlecającego i autora „automatyzacja”

## 5. Runner i instrukcja biegu

- [x] 5.1 `runner.py`: limit tur z odbioru, 80 gdy go brak; powód porażki nazywa limit tur; testy funkcji `command` i `outcome`
- [x] 5.2 `agent/run/CLAUDE.md`: pytanie tylko narzędziem pytań, z odpowiedzią domyślną, bez czekania

## 6. Rozmowa — wycięta

Operator 14.12: badania i automatyzacje prowadzi wyłącznie Claude Code, nigdy model OpenAI przez API. Rozmowa
workbencha nie dostaje narzędzi pytań; test listy narzędzi rozmowy pilnuje, że ich tam nie ma.

- [x] ~~6.1~~ (wycięte) Serwer narzędzi rozmowy: odczyt pytań, odpowiedź, pominięcie, wskazówka; test listy narzędzi (zespoły ich nie mają)
- [x] ~~6.2~~ (wycięte) Migracja promptu agenta (łańcuch `agent`): odpowiedź i wskazówka tylko na wyraźną prośbę operatora, z powiedzeniem, co zapisano

## 7. Terminal

- [x] 7.1 „Automations”: licznik otwartych pytań przy automatyzacji, panel pytań z wariantami, tekstem, „Pomiń” i wskazówką; trzy testy widoku: odpowiedź, odmowa (wygasło), odpowiedź odebrana bez działań
- [x] 7.2 „Artifacts”: pytania biegu obok otwartego artefaktu
- [x] 7.3 Formularz automatyzacji: pole limitu tur
- [x] 7.4 `pnpm test`, `lint`, `typecheck`, `contract:check`

## 8. iOS

- [x] 8.1 Lista automatyzacji z licznikiem pytań; szczegóły z pytaniami, odpowiedzią, pominięciem i wskazówką, bez Face ID
- [x] 8.2 Podgląd artefaktu: wejście do pytań jego biegu
- [x] 8.3 Testy: odpowiedź wariantem, nieudane żądanie zachowuje tekst, odpowiedź odebrana bez działań
- [ ] 8.4 Build Release na iPhone operatora

## 9. Laboratorium jako dane

- [ ] 9.1 Wdrożenie grup 2–8; `deploy-watch`
- [ ] 9.2 Skill `lab-koncepcje`, rewizja 2: `read_operator_input` i `leave_questions` zamiast notatki
- [ ] 9.3 Skill `lab-backtesty`: czyta artefakt „Koncepcje”, protokół badań, budżet nocy, klasyfikacja według zatwierdzonych progów, format artefaktu „Strategie i wyniki”, aktualizacja rejestru, pytania
- [ ] 9.4 Automatyzacja `lab-backtesty` (profil bez sieci, limit tur z pomiaru pilota); reguła alertu: `lab-koncepcje` zakończona powodzeniem → uruchom `lab-backtesty`; reguła push po `lab-backtesty`
- [ ] 9.5 Próba ręczna: jeden bieg każdej automatyzacji uruchomiony z terminala, przegląd obu artefaktów i strategii w grupie `Laboratorium`

## 10. Odbiór i dokumentacja

- [ ] 10.1 Odbiór: trzy kolejne noce — oba biegi ruszyły bez operatora, oba artefakty otwierają się z powiadomienia, strategie mają pochodzenie i etykiety, odpowiedź dana rano jest wymieniona w artefakcie następnej nocy
- [ ] 10.2 Próba granic na produkcji: bieg nie zmienia strategii operatora, backtest ponad budżet jest odrzucony
- [x] 10.3 README: pakiet `automations` (pytania, role), pakiet strategii (narzędzia badawcze), `modules/claude-agent/README.md`, `modules/workbench/README.md`; `CLAUDE.md` tylko jeśli zmienia się mapa, w granicach sufitu
- [ ] 10.4 `openspec validate strategy-lab --strict`; `review.md` według szablonu; archiwizacja po `automations-skills-artifacts`, `automations-in-the-app` i `strategy-groups-and-labels`, ze `scripts/trim-openspec-archive.sh`
