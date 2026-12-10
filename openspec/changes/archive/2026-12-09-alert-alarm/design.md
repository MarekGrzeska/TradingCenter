## Context

Pakiet alertów wysyła push wprost do APNs (`alerts/push.py`, `ApnsSender.send`): `aps.alert`, `sound: "default"`,
`apns-priority: 10`, plus `link`. Aplikacja iOS jest projektem Expo z wygenerowanym katalogiem `ios/` (w `.gitignore`):
wszystko natywne musi wynikać z `app.config.ts` i pluginów konfiguracji, bo `expo prebuild` odtwarza `ios/` od zera.
Cel wdrożenia aplikacji to iOS 16.4; telefon operatora to iPhone 17 Pro Max z iOS 26. Push działa w buildzie Release
podpisanym kontem deweloperskim (APNs sandbox).

AlarmKit (iOS 26): `AlarmManager.shared` z `requestAuthorization()` i `schedule(id:configuration:)`. Alarm gra przy
wyciszonym telefonie i w Skupieniu, ze zgodą operatora (`NSAlarmKitUsageDescription`). Apple nie dokumentuje planowania
alarmu z rozszerzenia powiadomień. Projekty open source (PushAlarm i inne) robią to z Notification Service Extension
wywoływanej flagą `mutable-content`.

## Goals / Non-Goals

**Goals:**
- Alarm słyszalny przy wyciszonym telefonie, bez otwierania aplikacji.
- Zapas, który nigdy nie jest gorszy od dzisiejszego pushu.
- Zero zmian dla reguł bez alarmu.

**Non-Goals:**
- Krytyczne alerty Apple (entitlement przyznawany aplikacjom medycznym i ratunkowym).
- Wybór dźwięku per reguła: jeden dźwięk aplikacji, marimba. Drugi dźwięk to osobna zmiana.
- Drzemka, powtarzanie alarmu, harmonogram („alarm tylko w nocy”).
- Szkic ze zdania nie rozpoznaje „obudź mnie”. Alarm włącza się przełącznikiem albo narzędziem agenta.
- Live Activity / Dynamic Island z odliczaniem: wystarczy systemowy ekran alarmu.

## Decisions

### 1. Rozszerzenie powiadomień planuje alarm, a nie push w tle

Rozszerzenie powiadomień (NSE) jest uruchamiane dla każdego pushu z `mutable-content: 1`, także przy aplikacji zamkniętej
przez operatora. Ma na pracę około 30 s.

Odrzucone: cichy push (`content-available`) budzący aplikację, która planuje alarm. iOS ogranicza takie pushe, nie
dostarcza ich do aplikacji zamkniętej przez użytkownika i może je opóźnić. Do alarmu to za mało pewne.

NSE planuje alarm na teraz, a powiadomienie przepuszcza dalej bez zmian. Systemowe powiadomienie z marimbą zostaje
w historii i jest zapasem, gdyby alarm nie wystartował. Gdy alarm wystartował, NSE wycisza dźwięk powiadomienia, żeby
marimba nie grała dwa razy naraz.

### 2. Próba jest pierwszym zadaniem i bramką

Planowanie alarmu z NSE to droga nieudokumentowana. Grupa zadań 1 buduje samo rozszerzenie z AlarmKit i dźwięk, bez
backendu. Push wysyłany jest ręcznie z konsoli Push Notifications w panelu Apple Developer, na token z rejestru urządzeń.

Kryterium próby: telefon zablokowany, wyciszony i w Skupieniu „Sen” gra alarm w ciągu kilku sekund od wysłania.

Jeśli NSE nie może planować alarmów, zmiana spada do samego głośnego pushu. To ten sam backend i ten sam przełącznik,
bez celu AlarmKit. Wtedy aktualizujemy `ios-alarm` (wymaganie „Push z alarmem staje się alarmem” usunięte) przed
dalszą pracą.

**Wynik próby (9.12.2026, iPhone 17 Pro Max, iOS 26):** zaliczona. Push o kształcie z decyzji 3, wysłany kluczem APNs
produkcji na token sandbox z rejestru, zamienia się w rozszerzeniu w alarm AlarmKit: telefon wyciszony gra marimbę w kilka
sekund. Drugi push z tym samym `alarm.fire` nie dzwoni drugi raz (przychodzi samo powiadomienie). „Otwórz” prowadzi na
wykres z `link`. Zgoda AlarmKit jest jedna dla aplikacji i rozszerzenia: wywołanie `schedule` z rozszerzenia przed zgodą
pokazało systemową prośbę w imieniu „TradingCenter”, a po zgodzie alarm zagrał bez zmian w kodzie.

**Poprawka po pierwszej nocy (10.12.2026):** dwa alarmy z produkcji (02:14 i 11:23) przyszły jako samo powiadomienie.
Rozszerzenie startuje na zimno przy każdym pushu, a wtedy `authorizationState` nie jest jeszcze `.authorized`, mimo
udzielonej zgody; warunek na zgodę przed `schedule` kończył więc sprawę bez próby zaplanowania alarmu. Pytanie o stan
przez `requestAuthorization` też nie działa z rozszerzenia (demon odmawia: brak `NSAlarmKitUsageDescription`, choć oba
pakiety go mają). Rozszerzenie nie sprawdza już zgody: woła `schedule`, które samo dzwoni, prosi o zgodę albo rzuca
błędem, i zapisuje wynik w logu telefonu. Próba z 9.12 tego nie wykryła, bo pushe szły co kilka minut.

### 3. Kształt pushu z alarmem

```json
{"aps": {"alert": {...}, "sound": "marimba.caf", "interruption-level": "time-sensitive", "mutable-content": 1},
 "link": "...", "alarm": {"fire": 1234}}
```

`interruption-level: time-sensitive` wymaga uprawnienia `com.apple.developer.usernotifications.time-sensitive`. Jest
dostępne bez wniosku i dodawane w `app.config.ts` (`ios.entitlements`). Przechodzi przez Skupienie, jeśli operator nie
wyłączył dla aplikacji „Pilnych powiadomień”, ale przełącznika wyciszenia nie przebija. Przebija go dopiero AlarmKit.

`sound: "marimba.caf"`: plik w pakiecie aplikacji, najwyżej 30 s, bo dłuższy iOS zastępuje domyślnym. Ta sama nazwa
służy jako dźwięk alarmu AlarmKit (`AlertSound.named`), który gra w pętli.

`alarm.fire` to identyfikator odpalenia. NSE robi z niego UUID alarmu (UUID v5 z przestrzeni aplikacji), więc drugi push
tego samego odpalenia planuje alarm o tym samym id i AlarmKit nie tworzy drugiego.

### 4. Dźwięk: syntetyzowany przez skrypt w repozytorium

Marimba pochodzi z wybranej przez operatora próbki: rosnące arpeggio C–E–G–C, cztery powtórzenia, coraz głośniej. Jest
syntetyzowana w czystym Pythonie (`modules/ios/scripts/make-alarm-sound.py`, ta sama metoda co `make-icon.py`).
Powtórzenia trwają do około 28 s. Skrypt zamienia WAV na `.caf` przez `afconvert`. Commitujemy skrypt i gotowy
`assets/sounds/marimba.caf`. Plik jest nasz, więc nie ma kwestii licencji. Dźwięków systemowych Apple dołączyć nie wolno.

### 5. Kod natywny: plugin konfiguracji i mały moduł Expo, w repozytorium

- `modules/ios/plugins/with-alarm-extension.js`: plugin konfiguracji, który przy `prebuild` dodaje cel NSE
  (`NotificationService.swift`, `Info.plist`) do projektu Xcode. Kopiuje też `marimba.caf` do zasobów aplikacji
  i rozszerzenia oraz ustawia rozszerzeniu cel wdrożenia 26.0. Aplikacja zostaje na 16.4: rozszerzenie na starszym iOS
  się nie uruchamia, a push z alarmem pokazuje się wtedy jak zapas.
- `modules/ios/modules/alarm-permission/`: lokalny moduł Expo (Swift) z dwiema funkcjami: `state()` (zgoda, brak,
  nieobsługiwany iOS) i `request()`. Na iOS < 26 `state()` zwraca „nieobsługiwany”.
- Przyciski alarmu. „Wyłącz” to systemowe zatrzymanie. „Otwórz” to `AlarmOpenIntent` (`LiveActivityIntent`, otwiera
  aplikację): zatrzymuje alarm i zostawia link alertu w `UserDefaults`. Aplikacja odbiera go `takePendingLink` przy
  wyjściu na pierwszy plan i prowadzi przez istniejący `openLink`. `OpenURLIntent` nie jest `LiveActivityIntent`, więc
  AlarmKit go nie przyjmie, a aplikacja nie słucha dziś linków z zewnątrz.

Odrzucone: pakiet npm z AlarmKit. Żaden nie obsługuje NSE, a kod natywny jest mały. Odrzucone także edytowanie `ios/`
ręcznie, bo `prebuild` je wymaże.

### 6. Backend: jedna kolumna i jedna gałąź w `send`

`rules.alarm boolean NOT NULL DEFAULT false` (migracja `alerts/0009`, pod blokadą 8120 jak każda). Walidacja odmawia
`alarm and not push_enabled` tym samym mechanizmem co inne odmowy zapisu, z defektem `alarm_without_push`. Kolejka
odpaleń niesie już `push_enabled` reguły. Dochodzi `alarm`, a `ApnsSender.send` dostaje `alarm_fire: int | None`
i z niego buduje kształt z decyzji 3.

`DraftIn` nie dostaje `alarm`. Formularze zachowują własny stan przełącznika po wypełnieniu ze szkicu.

## Risks / Trade-offs

- [Apple zabroni planowania alarmów z NSE w przyszłej wersji iOS] → zapas z decyzji 1 działa nadal; próba (2) to sprawdza dziś.
- [Rozszerzenie wymaga osobnego identyfikatora i profilu] → podpis automatyczny `expo run:ios` z `-allowProvisioningUpdates`;
  jeśli nie zadziała, operator raz dodaje identyfikator w panelu Apple Developer (zadanie w grupie 1).
- [Operator wyłączy „Pilne powiadomienia” dla aplikacji] → alarm AlarmKit tego nie potrzebuje; zapas wtedy nie przebija Skupienia.
  Formularz mówi o tym w notce przy przełączniku.
- [Alarm co odpalenie przy regule w trybie powtarzania] → sufit wysyłek na godzinę obejmuje push z alarmem; formularz sugeruje
  regułę jednorazową przy alarmie (notka, nie wymuszenie).
- [Dwa telefony operatora] → każdy gra swój alarm; to zamierzone.

## Migration Plan

Migracja `0009` dodaje kolumnę z wartością domyślną: wdrożenie bez kroku operatora, wycofanie obrazu zostawia kolumnę,
której stary kod nie czyta. Aplikacja ze starym buildem dostaje push z alarmem jako time-sensitive z nieznanym dźwiękiem
(iOS gra domyślny) — nic się nie psuje. Kolejność: backend może wejść przed buildem aplikacji.
