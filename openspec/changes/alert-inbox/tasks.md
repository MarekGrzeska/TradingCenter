## 1. Pakiet alertów

- [x] 1.1 Migracja `alerts/0010`: `fires.rule_name`, `fires.target`, uzupełnienie z `rules` i `link_of`, `rule_id` `NULL`-owalny `ON DELETE SET NULL`; `downgrade`
- [x] 1.2 Zapis odpalenia wypełnia `rule_name` i `target`; `link_of` odpalenia daje `tradingcenter://alerts/fires/<id>`, push z alarmem i bez ma ten sam link
- [x] 1.3 `GET /fires` (kursor `before`, `limit` ≤ 50, `next`) i `GET /fires/{id}` (404), `FirePageOut`/`FireSummaryOut`/`FireDetailOut`, ta sama rola `admin` co `/rules`
- [x] 1.4 `db-cost-check` zapytania listy na bazie dev (EXPLAIN: skan klucza głównego z limitem)
- [x] 1.5 Opis `delete_alert_rule` i `DELETE /rules/{id}`: usuwa regułę, historia zostaje
- [x] 1.6 Testy: `db` — odpalenie przeżywa usunięcie reguły i ma jej nazwę; stronicowanie bez powtórzeń i luk; reguła tylko-Telegram jest na liście; jednostkowe — link pushu wskazuje odpalenie; odmowa dla `viewer` (jeden test na trasę)
- [x] 1.7 `contract-sync` (terminal i iOS)

## 2. Aplikacja iOS

- [x] 2.1 `parsePushLink`: `alerts/fires/<id>` → `{ kind: "fire" }`; stare adresy bez zmian (test parsera)
- [x] 2.2 Segment „Alerty” w `ArchivesScreen` tylko dla `admin`; `AlertsPane` z doczytywaniem kursorem
- [x] 2.3 Widok alertu (arkusz): pełny tekst do zaznaczenia, reguła, chwila, skutek w kanałach, przycisk miejsca przez `parsePushLink(target)`
- [x] 2.4 `PushBridge` i „Otwórz” alarmu: `fire` → Archiwa → Alerty → arkusz odpalenia
- [x] 2.5 Testy wg zasady CRUD: lista i otwarcie alertu, błąd ładowania, brak segmentu dla `viewer`

## 3. Odbiór

- [x] 3.1 Build Release na iPhone operatora **przed** wdrożeniem backendu (stary build nie zna nowego linku)
- [ ] 3.2 Wdrożenie; `deploy-watch`
- [ ] 3.3 Na produkcji: Archiwa → Alerty pokazuje historię sprzed wdrożenia z nazwami reguł; push nowego odpalenia otwiera alert; przycisk prowadzi na wykres; reguła testowa usunięta — jej odpalenie zostaje
- [ ] 3.4 README pakietu alertów i aplikacji; `review.md`; archiwizacja
