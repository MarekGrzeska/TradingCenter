## 1. Próba na telefonie (bramka)

- [x] 1.1 `modules/ios/scripts/make-alarm-sound.py`: marimba z próbki `4-marimba`, powtórzenia do ~28 s, `afconvert` do `assets/sounds/marimba.caf`; commit skryptu i pliku
- [x] 1.2 Plugin `plugins/with-alarm-extension.js`: cel NSE (Swift, iOS 26), `marimba.caf` w zasobach aplikacji i rozszerzenia, uprawnienie time-sensitive i `NSAlarmKitUsageDescription` w `app.config.ts`
- [x] 1.3 `NotificationService.swift`: znacznik `alarm.fire` → UUID v5 → `AlarmManager.schedule` na teraz z nazwą reguły, dźwiękiem marimby, „Wyłącz” i „Otwórz” (`AlarmOpenIntent`: zostawia `link` aplikacji, która go otwiera po wyjściu na pierwszy plan); po sukcesie wycisza dźwięk powiadomienia, po błędzie przepuszcza je bez zmian
- [x] 1.4 Moduł `modules/alarm` (`state`, `request`, `takePendingLink`); zgodę prosi od razu przełącznik z 3.2, bez tymczasowego wywołania przy starcie
- [x] 1.5 Build Release na iPhone operatora; podpis rozszerzenia (identyfikator w panelu Apple, jeśli automatyczny nie wystarczy)
- [x] 1.6 Próba: push z konsoli Push Notifications Apple na token z rejestru — telefon zablokowany, wyciszony, Skupienie „Sen” → alarm w kilka sekund; drugi ten sam push → jeden alarm; „Otwórz” otwiera link. Wynik zapisany w `design.md`; jeśli NSE nie może planować alarmów — zaktualizować `ios-alarm` przed grupą 2

## 2. Pakiet alertów

- [x] 2.1 Migracja `alerts/0009`: `rules.alarm boolean NOT NULL DEFAULT false`
- [x] 2.2 `alarm` w `RuleIn`/`RuleOut`, `store.py` (zapis, odczyt, kolejka odpaleń), odmowa `alarm_without_push` w walidacji
- [x] 2.3 `ApnsSender.send(..., alarm_fire)`: kształt z decyzji 3; `delivery.py` przekazuje identyfikator odpalenia tylko dla reguły z alarmem
- [x] 2.4 Testy: odmowa alarmu bez pushu (jednostkowy), kształt pushu z alarmem i bez (jednostkowy na `send` z wstrzykniętym klientem), jedna próba `db` że flaga przeżywa zapis i dociera do kolejki
- [x] 2.5 Narzędzia agenta: pole `alarm` w schemacie zapisu reguły z opisem; test powierzchni narzędzi bez zmian ponad pole
- [x] 2.6 `contract-sync`: kontrakt alertów w terminalu i aplikacji iOS

## 3. Formularze

- [x] 3.1 Terminal: pole „Alarm” obok pushu (nieaktywne bez pushu, gaśnie z pushem), znacznik alarmu na liście reguł; szkic nie rusza pola; testy wg zasady CRUD
- [x] 3.2 iOS: przełącznik „Alarm” w `RuleSheet` (tylko przy pushu), `form.ts` niesie `alarm`, szkic nie rusza przełącznika; pierwsze włączenie wywołuje `request`; notka przy odmowie i na iOS < 26; usunąć tymczasowe wywołanie z 1.4
- [x] 3.3 Testy iOS: przełącznik gaśnie z pushem, szkic go zachowuje, notka przy odmowie (moduł natywny zamockowany)

## 4. Odbiór

- [ ] 4.1 Wdrożenie; `deploy-watch`
- [x] 4.2 Build Release na iPhone operatora
- [ ] 4.3 Na produkcji: reguła z alarmem na bliskim poziomie US100 (jednorazowa) — telefon wyciszony gra alarm; „Otwórz” prowadzi na wykres; ta sama reguła bez alarmu daje zwykły push
- [ ] 4.4 README (`modules/ios/README.md`: rozszerzenie, plugin, dźwięk; `modules/workbench/README.md` jeśli trzeba); `review.md`; archiwizacja
