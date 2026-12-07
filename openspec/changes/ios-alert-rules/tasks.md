## 1. Pakiet alertów

- [x] 1.1 Migracja `0006`: `rules.destination` bez `NOT NULL`, `CHECK (destination IS NOT NULL OR push_enabled)`
- [x] 1.2 Kontrakt: `RuleIn/RuleOut.destination: str | None`, `CatalogOut.pushing` i `devices`, `DraftIn.push_enabled`
- [x] 1.3 Walidacja: wada „reguła nikogo nie powiadomi” przy `destination`; bot bez adresata to wada; `reach` przepuszcza brak adresata
- [x] 1.4 Doręczenie reguły tylko z pushem (stan za pushem, sufit, reguła jednorazowa, wiadomość o zdławieniu pushem)
- [x] 1.5 Szkic: `push_enabled` z prośby, zdanie bez adresata przy pushu bez wady
- [x] 1.6 Narzędzie `alert_rules`, trasa stanu i `destinations_in_use` znoszą regułę bez adresata
- [x] 1.7 Testy: walidacja (jednostkowe), doręczenie i migracja (`db`), szkic, katalog

## 2. Kontrakty

- [x] 2.1 `contract-sync`: terminal i iOS `contract.alerts.generated.ts`

## 3. Terminal

- [x] 3.1 `alertsApi.ts`: `destination: string | null`, katalog z `pushing`/`devices`
- [x] 3.2 Formularz: opcja „tylko push”, `formProblem` bez adresata przy pushu, lista mówi o pushu
- [x] 3.3 Testy `present` i `alertsApi`

## 4. iOS

- [x] 4.1 `ApiError` niesie wady odmowy 422
- [x] 4.2 `src/alerts/form.ts`: formularz z katalogu na typach drutu (pusty, z reguły, do zapisu, podgląd szablonu, problem formularza)
- [x] 4.3 `src/alerts/RuleSheet.tsx`: arkusz reguły (źródło, kanały, rytm, szablon, zdanie, historia, usunięcie)
- [x] 4.4 Sygnały → Alerty: „Nowa reguła”, wiersz otwiera arkusz, kanały w wierszu
- [x] 4.5 Testy: model formularza; arkusz — zapis, odmowa przy polu, usunięcie

## 5. Dokumentacja

- [x] 5.1 `modules/workbench/alerts/README.md`, `modules/ios/README.md`

## 6. Operator (poza kodem)

- [ ] 6.1 Archiwizacja `ios-app` przed archiwizacją tej zmiany
- [ ] 6.2 Sekrety APNs w środowisku GitHub `vps`: `ALERTS_APNS_KEY` (treść `AuthKey_735QG4FX3N.p8` w jednej linii, `\n` zamiast nowych linii), `ALERTS_APNS_KEY_ID=735QG4FX3N`, `ALERTS_APNS_TEAM_ID=J52WKP6Y8R`, `ALERTS_APNS_TOPIC` = bundle id aplikacji (`IOS_BUNDLE_ID`, domyślnie `dev.tradingcenter.app`); potem deploy
- [ ] 6.3 Na telefonie: reguła tylko z pushem, odpalenie, push dochodzi i otwiera wykres
