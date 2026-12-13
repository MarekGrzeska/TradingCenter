## 1. Pakiet strategii: dane i reguły

- [x] 1.1 Migracja `0008`: kolumny `label_group`, `status`, `tags`, `origin`, `origin_automation`, `origin_run_id` na `strategies`; pochodzenie uzupełnione z autora rewizji 1; test `db` migracji na bazie z istniejącymi strategiami
- [x] 1.2 Reguły etykiet jako funkcje czyste (stany, normalizacja tagów, sufity, grupa bez rozróżniania wielkości liter) z testami jednostkowymi
- [x] 1.3 `store.py`: pochodzenie przy `create`, zapis etykiet wielu strategii w jednej transakcji (wszystko albo nic), lista z filtrami i z ostatnim zakończonym uruchomieniem
- [x] 1.4 `db-cost-check` zapytania listy przy 2 tys. strategii i 50 tys. uruchomień; przy złej klasie — wynik ostatniego uruchomienia na wierszu strategii (design, decyzja 6); wynik w opisie PR

## 2. Kontrakt, trasy, narzędzia

- [x] 2.1 `contract.py`: pola etykiet, pochodzenia i ostatniego uruchomienia w `StrategyOut`, ciało `POST /strategies/labels`; filtry w `GET /strategies`
- [x] 2.2 Trasy; testy: dwa filtry łącznie, zapis zbiorczy z jedną nieistniejącą strategią, `viewer`
- [x] 2.3 `label_strategy` i filtry, sufit oraz grupy w użyciu w `list_strategies`; rejestr rozmowy tak, rejestr zespołów nie (test listy narzędzi zespołu)
- [x] 2.4 Sufit znaków powierzchni narzędzi pakietu — podnieść świadomie, jeśli trzeba
- [x] 2.5 Migracja promptu agenta (łańcuch `agent`): etykiety na prośbę operatora, nazwa grupy z istniejących
- [x] 2.6 `contract-sync`: kontrakty strategii terminala i iOS

## 3. Terminal

- [x] 3.1 `order.ts`: podział na sekcje według sześciu kluczy, sortowanie strategii i sekcji, filtry — funkcje czyste z testami jednostkowymi (tag powiela strategię, brak wyniku na końcu, sekcja bez wartości ostatnia)
- [x] 3.2 Pasek nad listą: podział, sortowanie, filtry, przełącznik odrzuconych z licznikiem; stan pamiętany w przeglądarce
- [x] 3.3 `StrategyList`: zwijane sekcje z licznikami, stan i tagi na karcie, pochodzenie z automatyzacji
- [x] 3.4 Panel etykiet otwartej strategii z podpowiedzią grup; zaznaczanie wielu i działanie zbiorcze; trzy testy widoku: zapis, odmowa z powodem, filtr bez wyników
- [x] 3.5 `RunFilters` w Backtests: grupa, stan, tag strategii
- [x] 3.6 `pnpm test`, `lint`, `typecheck`, `contract:check`; scenariusz e2e: podział według grupy i zmiana grupy zaznaczonych

## 4. Wdrożenie i odbiór

- [ ] 4.1 Wdrożenie; `deploy-watch`; lista w terminalu na produkcji pokazuje pochodzenie istniejących strategii
- [ ] 4.2 Jednorazowe etykiety: agent proponuje grupę, stan i tagi dla istniejących strategii w tabeli, operator zatwierdza, agent zapisuje `label_strategy`
- [x] 4.3 README pakietu strategii i `modules/workbench/README.md`, jeśli opis pakietu się zmienia
- [ ] 4.4 `openspec validate strategy-groups-and-labels --strict`; `review.md` według szablonu; archiwizacja ze `scripts/trim-openspec-archive.sh`
