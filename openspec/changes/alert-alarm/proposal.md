## Why

Push alertu przychodzi dziś z dźwiękiem domyślnym: telefon wyciszony przełącznikiem albo w Skupieniu (noc, spotkanie)
nie wydaje dźwięku, a niektóre alerty — poziom przebity w nocy, strefa na otwarciu — operator chce usłyszeć jak budzik.
Krytyczne alerty Apple, które przebijają wyciszenie, są przyznawane aplikacjom medycznym i ratunkowym, nie tej.
iOS 26 daje AlarmKit: alarm aplikacji działa jak budzik z Zegara — gra przy wyciszonym telefonie i w Skupieniu, na
pełnym ekranie, aż operator go wyłączy.

## What Changes

- Reguła alertu dostaje flagę `alarm` (domyślnie wyłączoną). Ma sens tylko z pushem: reguła z alarmem bez pushu jest
  odmową zapisu.
- Push reguły z alarmem jest inny niż zwykły: poziom „pilny” (time-sensitive), który przechodzi przez Skupienie,
  własny dźwięk alarmu — marimba (rosnące arpeggio, coraz głośniej), zsyntetyzowana na potrzeby tej aplikacji —
  i znacznik, po którym telefon rozpoznaje alarm. Zwykły push się nie zmienia.
- Aplikacja na iPhone'a dostaje rozszerzenie powiadomień (Notification Service Extension), które w chwili odbioru
  pushu z alarmem planuje alarm AlarmKit na „teraz”: gra marimbą w pętli przy wyciszonym telefonie, z przyciskiem
  „Wyłącz” i „Otwórz”, który prowadzi tam, gdzie link alertu. Jedno odpalenie daje jeden alarm, także gdy Apple
  doręczy push dwa razy.
- Gdy alarmu nie da się zaplanować (iOS starszy niż 26, brak zgody na alarmy, rozszerzenie nie zdążyło), zostaje
  głośny push z marimbą — alarm nigdy nie jest gorszy od zwykłego pushu.
- Aplikacja prosi o zgodę na alarmy, gdy operator pierwszy raz włącza alarm w regule, i pokazuje przy przełączniku,
  że zgody nie ma.
- Przełącznik „Alarm” w formularzu reguły w terminalu i w aplikacji, aktywny tylko przy włączonym pushu. Narzędzia
  agenta piszą regułę tym samym kontraktem, więc agent może założyć regułę z alarmem, gdy operator o to poprosi.
- Pierwszy krok to próba na iPhonie operatora: czy rozszerzenie powiadomień może zaplanować alarm AlarmKit. Apple
  tego nie dokumentuje (są działające przykłady), więc od wyniku próby zależy, czy zmiana idzie dalej w tym kształcie.

## Capabilities

### New Capabilities

- `alerts-alarm`: flaga alarmu w regule, odmowa alarmu bez pushu, osobny kształt pushu z alarmem.
- `ios-alarm`: alarm AlarmKit planowany z pushu, zapas w postaci głośnego pushu, zgoda na alarmy, przełącznik
  w formularzu reguły na telefonie.

### Modified Capabilities

- `terminal-alerts`: przełącznik „Alarm” w formularzu reguły (wymaganie dodane, istniejące się nie zmieniają).

Wymagania pushu (`alerts-push`, `ios-alerts`) leżą jeszcze w niezarchiwizowanych zmianach `ios-app`
i `ios-alert-rules`, dlatego alarm jest opisany jako nowe capability, a nie zmiana tamtych — ta zmiana nie czeka na
ich archiwizację.

## Impact

- `modules/workbench/alerts`: kolumna `alarm` w `rules` (migracja `0009`), `RuleIn`/`RuleOut`, walidacja,
  `push.py` (kształt pushu z alarmem), narzędzia agenta (pole w kontrakcie). Kontrakt alertów się zmienia —
  regeneracja w terminalu i aplikacji iOS (`contract-sync`).
- `modules/terminal`: formularz reguły (`dialogs.tsx`, `alertsApi.ts`).
- `modules/ios`: nowy cel natywny (rozszerzenie powiadomień w Swifcie) dodawany pluginem konfiguracji Expo,
  mały moduł natywny z zapytaniem o zgodę AlarmKit, plik dźwięku `marimba.caf`, uprawnienie time-sensitive,
  `NSAlarmKitUsageDescription`; formularz reguły (`RuleSheet.tsx`, `form.ts`). Build Release na telefon operatora.
- Apple Developer: nowy identyfikator rozszerzenia (`<bundle>.NotificationService`) i możliwość time-sensitive
  w App ID — podpis automatyczny.
- Bez zmian: Telegram, sufit wysyłek, ponawianie, rejestr urządzeń.
