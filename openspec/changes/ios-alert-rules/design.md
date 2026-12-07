## Context

Push istnieje od zmiany `ios-app` jako przełącznik `push_enabled` reguły, która zawsze ma adresata Telegrama. Ta zmiana
robi z pushu kanał równorzędny i daje telefonowi edycję reguł. Backend APNs, rejestr urządzeń i linki w aplikacji są
gotowe i się nie zmieniają.

## Goals / Non-Goals

**Goals:** reguła tylko z pushem; pełna edycja reguły na telefonie z tego samego katalogu co terminal; ten sam zapis,
ta sama walidacja i te same odmowy co z terminala.

**Non-Goals:** zdarzenie albo reguła z telefonu w pakiecie innym niż `alerts`; wybór, na które z kilku urządzeń iść
(push idzie na każde aktywne, jak dotąd); konfiguracja Telegrama z telefonu (adresaci i boty zostają w terminalu).

## Decisions

### D1. `destination` staje się opcjonalny, a nie listą kanałów

Rozważone: `channels: ["telegram", "push"]` w miejsce `destination` + `push_enabled`. Odrzucone: zmienia kształt każdej
reguły w obu ekranach, w narzędziach rozmowy i w szkicu, a `push_enabled` już jest i działa. Wybrane: `destination: str |
None` i jedna reguła walidacji „co najmniej jeden kanał”, pilnowana też w bazie (`CHECK (destination IS NOT NULL OR
push_enabled)`), bo reguła bez kanału to reguła, która milczy zawsze i wygląda jak spokojna.

### D2. Stan odpalenia reguły tylko z pushem idzie za pushem

Rozważone: nowy stan `state = "no_telegram"` obok `push_state`. Odrzucone: sufit na godzinę liczy `delivered`, reguła
jednorazowa wyłącza się po `delivered`, a historia w obu ekranach czyta `state` jako „dotarła”. Każde z tych miejsc
trzeba by uczyć nowego stanu. Wybrane: push doręczony to `state = delivered`; push nieudany albo niemożliwy (brak APNs,
brak urządzenia) to `undeliverable` z powodem pushu; push przejściowy ponawia całe odpalenie w tym samym oknie.

### D3. Telefon ma własny model formularza, nie kod terminala

Rozważone: przenieść `present.ts` terminala do pakietu w `packages/`. Odrzucone: terminal pracuje na typach domenowych
po swoich mapperach (camelCase), telefon na typach drutu z wygenerowanego kontraktu, a nowy pakiet to trzy warunki
z `docs/architecture.md` dla ~250 linii. Wybrane: `modules/ios/src/alerts/form.ts` na typach drutu, jak pocket, który
dzieli z terminalem kontrakt i żadnego kodu. Tabela porównań na typ atrybutu jest jedyną wspólną regułą; serwer i tak
odmawia reszty, a telefon pokazuje odmowę przy polu.

### D4. Szkic dostaje przełącznik pushu z formularza

Rozważone: model sam decyduje o kanale ze zdania („na telefon”). Odrzucone: kanał to wybór ekranu, a nie treści, i jest
już widoczny w formularzu; model zgadujący kanał to ta sama pomyłka co model zgadujący adresata. Wybrane: `DraftIn.push_enabled`
— przy włączonym pushu zdanie bez adresata daje regułę bez Telegrama zamiast wady.

## Risks / Trade-offs

- [Obraz sprzed zmiany czyta regułę bez adresata] → `rules.out` starego obrazu zbudowałby `RuleOut` z `None` i padł
  na walidacji. Wycofanie obrazu po utworzeniu takiej reguły psuje listę reguł do czasu jej usunięcia. Akceptowane:
  `deploy.sh` wycofuje tylko niezdrowy obraz, zanim ktokolwiek zapisze regułę z telefonu.
- [Push bez kluczy] → katalog mówi `pushing: false`, a oba formularze ostrzegają, że reguła tylko z pushem nic nie powie.
