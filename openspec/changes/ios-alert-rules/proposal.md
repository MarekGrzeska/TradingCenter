## Why

Alert dziś zawsze idzie przez Telegram: `RuleIn.destination` jest obowiązkowy, a push na iPhone'a (zmiana `ios-app`) jest
tylko dodatkiem do reguły, która i tak ma adresata Telegrama. Regułę tworzy się wyłącznie w zakładce Alerty terminala,
a telefon umie ją tylko włączyć albo wyłączyć. Operator chce zakładać i zmieniać alerty z telefonu i dostawać je pushem
jako alternatywą dla Telegrama, przy czym Telegram zostaje: każda reguła wybiera kanał — Telegram, push albo oba.

## What Changes

- **Reguła bez Telegrama.** Adresat Telegrama staje się opcjonalny. Reguła MUST mieć co najmniej jeden kanał: adresata
  albo włączony push. Reguła bez żadnego jest odmową zapisu przy polu `destination`.
- **Doręczenie reguły tylko z pushem**: stan odpalenia idzie za wynikiem pushu (doręczone, nie do doręczenia), brak bramy
  Telegrama jej nie dotyczy, sufit na godzinę obowiązuje jak dotąd, a wiadomość o zdławieniu idzie pushem.
- **Katalog mówi, czy push dotrze**: `pushing` (są ustawienia APNs) i `devices` (ile telefonów jest zarejestrowanych).
  Formularz w obu ekranach ostrzega, zanim operator zapisze regułę, która nikomu nic nie powie.
- **Szkic ze zdania zna przełącznik pushu** (`DraftIn.push_enabled`): zdanie bez adresata przy włączonym pushu daje regułę
  tylko z pushem, a nie wadę „nikogo nie powiadamia”.
- **iOS, zakładka Sygnały → Alerty**: nowa reguła, edycja i usunięcie w arkuszu zbudowanym z `GET /alerts/catalog`
  (źródło, narzędzie, argumenty, pole, porównanie, próg, zdarzenie i filtr, kanały, rytm, szablon z podglądem), szkic ze
  zdania, odmowa pokazana przy polu, historia odpaleń reguły z wynikiem Telegrama i pushu. Nowa reguła z telefonu ma push
  włączony i Telegram wyłączony; oba da się zmienić.
- **Terminal**: pole „Kogo powiadomić” ma opcję „tylko push”, lista reguł pokazuje kanały.
- Sekrety APNs są już przewodowane przez deploy (`ALERTS_APNS_*`, opcjonalne); w środowisku `vps` ich brak, więc dziś
  każdy push kończy się „brak APNs”. Ich ustawienie to krok operatora, opisany w `tasks.md` (sekcja 6).

## Capabilities

### New Capabilities
- `ios-alerts`: tworzenie, zmiana i usuwanie reguł alertów z telefonu, szkic ze zdania, historia reguły.

### Modified Capabilities
- `alerts-rules`: reguła ma kanały zamiast obowiązkowego adresata Telegrama.
- `alerts-delivery`: doręczenie i zdławienie reguły tylko z pushem.
- `alerts-api`: katalog mówi o pushu i urządzeniach.
- `alerts-drafts`: szkic zna przełącznik pushu z formularza.
- `terminal-alerts`: adresat Telegrama jest opcjonalny przy włączonym pushu.
- `ios-app`: zakres zakładki Sygnały obejmuje edycję reguł alertów (wymaganie „Pięć zakładek i zakres ekranów”).
  Zmiana `ios-app` nie jest jeszcze zarchiwizowana: MUST zostać zarchiwizowana przed tą.

## Impact

- `modules/workbench/alerts`: `contract.py`, `validation.py`, `reach.py`, `delivery.py`, `drafts.py`, `proposing.py`,
  `routers/catalog.py`, `store.py`, `tools/reading.py`; migracja `0006` zdejmuje `NOT NULL` z `rules.destination`
  (tylko rozluźnia, stary kod czyta nowe dane bez błędu, oprócz reguły bez adresata, której stary kod nie zapisze).
- Kontrakty: terminal i iOS regenerują `contract.alerts.generated.ts`.
- `modules/terminal/src/alerts`: mapowanie `destination: string | null`, opcja „tylko push”.
- `modules/ios/src/alerts` (nowe), `src/signals/SignalsScreen.tsx`, `src/api/http.ts` (wady z odmowy 422).
- Bez zmian w `infra/`, Compose i liście wołających: telefon ma już dostęp do `/alerts` (`IOS_APPLICATION_ID`).
- `review.md` powstanie przy zamknięciu tylko, jeśli test na urządzeniu znajdzie coś wartego zapisania.
