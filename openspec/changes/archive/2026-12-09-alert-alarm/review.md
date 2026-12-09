## Verdict

Wdrożone 9.12.2026 (#460, `768cf977`): reguła z pushem może mieć alarm, a push takiej reguły zamienia się na iPhonie w
alarm AlarmKit, który gra przy wyciszonym telefonie i w Skupieniu. Próba bramkowa przeszła na telefonie operatora przed
merge'em; dwie rzeczy są świadomie sprawdzone tylko testem z zamockowanym modułem natywnym — prośba o zgodę z przełącznika
i zapas (głośny push) przy odmowie — bo zgoda udzielona raz nie daje się powtórzyć bez usunięcia aplikacji.

## Verified

- `uv run pytest tests/alerts -q` (workbench): 252 passed; `-m db`: 119 passed (testcontainers, lokalnie).
- `uv run ruff check .`: All checks passed; `uv run pyright`: 0 errors.
- Terminal: `vitest run src/alerts` 53 passed; `tsc -b --noEmit`, `eslint .`, `contract:check` (Every contract is up to date).
- iOS: `jest` 175 passed (31 suites); `tsc -p . --noEmit`; `contract:check` (Every contract is up to date).
- `openspec validate alert-alarm --strict`: valid.
- CI #460: `workbench`, `ios`, `terminal`, `openspec` success; `deploy-vps` success, workbench `768cf977` healthy,
  `alembic_version` alertów = `0009`.
- Na telefonie (iPhone 17 Pro Max, iOS 26), push o kształcie `payload_of` kluczem APNs produkcji na token sandbox:
  wyciszony telefon gra alarm marimbą w kilka sekund (odpalenia 900004, 900005); ten sam `alarm.fire` drugi raz — samo
  powiadomienie, bez alarmu (dwukrotnie); „Otwórz” otwiera wykres US100.
- Logi telefonu (`log collect`): rozszerzenie uruchamia się przy każdym pushu z `mutable-content`; przed zgodą sprawdza
  `authorizationState` i oddaje powiadomienie bez planowania — zgoda AlarmKit jest jedna dla aplikacji i rozszerzenia.
- 4.3: reguła 13 „Test alarmu US100 (4.3)” na produkcji (warunek `abs(close - 26738) gte 8`, jednorazowa) odpaliła o 17:53:53 UTC (odpalenie 326, `delivered`/`delivered`): alarm zagrał, „Otwórz” otworzył wykres US100; reguła usunięta po próbie. Druga połowa 4.3 (ta sama reguła bez alarmu) pominięta — kształt zwykłego pushu trzyma test jednostkowy.

## Findings

| Severity | Where | Finding | Status |
|---|---|---|---|
| Low | `modules/ios/ios/` (generowany) | Build Release z 8.12 22:59 powstał przed `expo prebuild`, który dodał rozszerzenie; zadanie 4.2 było odhaczone na buildzie, który rozszerzenie co prawda miał (logi z 17:46), ale nie dało się tego poznać z `DerivedData`. Na przyszłość: po zmianie pluginu `prebuild`, potem build, i `ls TradingCenter.app/PlugIns`. | Wiedza, nie kod |
| Low | rejestr `devices` | Aktywne są dwa tokeny sandbox (id 1 i 5); push idzie na oba, a 1 to najpewniej stara instalacja, której Apple jeszcze nie nazwał martwą. Nieszkodliwe — wyłączy się sam przy pierwszym `BadDeviceToken`. | Bez zmian |

## Spec coverage

| Requirement / Scenario | Proven by |
|---|---|
| Reguła może mieć alarm tylko przy pushu / Alarm bez pushu | `test_validation.py::test_an_alarm_without_push_is_refused_at_the_alarm`; tabela: `rules_alarm_needs_push` |
| Reguła może mieć alarm tylko przy pushu / Reguła sprzed zmiany | migracja `0009` (`DEFAULT false`); `test_push.py::test_an_alarm_push_goes_through_focus_and_names_its_fire_and_a_plain_one_is_as_before` (zwykły push bez zmian) |
| Push z alarmem ma własny kształt / Odpalenie reguły z alarmem | `test_push.py::test_a_rule_with_an_alarm_pushes_its_fire_as_an_alarm` (db) |
| Push z alarmem ma własny kształt / Zwykła reguła po wdrożeniu | `test_push.py::test_an_alarm_push_goes_through_focus_and_names_its_fire_and_a_plain_one_is_as_before` |
| Push z alarmem staje się alarmem / Przebity poziom w nocy | próba na telefonie 9.12 (Verified) |
| Push z alarmem staje się alarmem / Ten sam push dwa razy | próba na telefonie 9.12 (900004, 900005 dwa razy) |
| Push z alarmem staje się alarmem / Otwórz z alarmu | próba na telefonie 9.12 |
| Bez alarmu zostaje głośny push / Brak zgody na alarmy | luka — zob. Gaps |
| Zgoda na alarmy jest proszona przy pierwszym alarmie / Pierwsze włączenie alarmu | `SignalsScreen.test.tsx` „asks for alarms when the alarm is first switched on, saves it anyway, and drops it with push” (moduł natywny zamockowany) |
| Formularz reguły na telefonie ma przełącznik alarmu / Wyłączenie pushu | ten sam test `SignalsScreen.test.tsx`; `form.test.ts` „sends an alarm only with push…” |
| Formularz reguły ma przełącznik alarmu (terminal) / Reguła z alarmem z terminala | `present.test.ts` „keeps an alarm only while push is on”; `alertsApi.test.ts` (mapowanie `alarm`) |

## Gaps

- **Brak zgody na alarmy** — zachowanie przy odmowie (powiadomienie time-sensitive z marimbą, bez alarmu) widziane tylko
  przy zgodzie jeszcze nieudzielonej, nie przy odmowie; kod przepuszcza powiadomienie bez zmian, gdy `ring` zwraca `false`.
- **Prośba o zgodę z przełącznika** na prawdziwym telefonie nie była widziana: zgodę dało okno wywołane przez build
  diagnostyczny rozszerzenia. Sprawdzi to pierwsza instalacja na czystym telefonie.
- **Znacznik alarmu na liście reguł w terminalu** nie ma własnego testu („tekst się pojawia” nie jest testem wg zasad).
