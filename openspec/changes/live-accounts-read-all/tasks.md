## 1. Brama konta realnego

- [x] 1.1 `pool.py`: `for_account(account_id, *, read=False)` — na koncie realnym odczyt innego konta loginu bierze sesję z puli (z weryfikacją listy dostawcy), zapis dalej odmową
- [x] 1.2 `app.py`: zależność `account_reader` dla `GET /positions` i `GET /working-orders`; `GET /accounts?all=true` zwraca całą listę loginu realnego
- [x] 1.3 Testy: lista domyślna i `?all=true` (aktywne tylko przypięte), odczyt pozycji innego konta, konto spoza loginu odmówione, każda trasa zapisu z innym kontem odmówiona bez żądania do dostawcy
- [x] 1.4 `uv run pytest` · `ruff check .` · `pyright` w `capital-gateway`

## 2. Kontrakt

- [x] 2.1 Skill `contract-sync`: migawka OpenAPI bramy w `trading-mcp` i `contract.py check`

## 3. Terminal

- [x] 3.1 `liveAccountApi.ts`: `listAccounts` z `?all=true`; `listPositions`/`listWorkingOrders` z opcjonalnym kontem w `X-Capital-Account`
- [x] 3.2 `LiveAccountSection.tsx`: tabela kont realnych z oznaczeniem „traded by this system”, wybór konta do podglądu, „Close everything” tylko przy koncie przypiętym, potwierdzenie nazywa konto
- [x] 3.3 `LiveAccountSection.test.tsx`: podgląd innego konta bez przycisku zapisu; `pnpm test` · `lint` · `typecheck`

## 4. iOS

- [x] 4.1 `accounts/api.ts` i `useAccounts.ts`: lista z `?all=true`, odczyty z kontem wybranym
- [x] 4.2 `AccountScreen.tsx`: karty kont live z wyborem, oznaczenie konta handlowanego tekstem, „Zamknij wszystko” tylko przy nim
- [x] 4.3 `openspec/changes/ios-app/specs/ios-accounts/spec.md`: tekst wymagania o kontach live (D4)
- [ ] 4.4 `pnpm test` · `typecheck` · `contract:check`; `EXPO_PUBLIC_LIVE_GATEWAY_URL` w `.env.local` operatora i build Release

## 5. Zamknięcie

- [x] 5.1 `openspec validate live-accounts-read-all --strict`
- [ ] 5.2 Po wdrożeniu: terminal i iPhone pokazują wszystkie konta realne; `trading-mcp-live` `list_accounts` dalej jedno
