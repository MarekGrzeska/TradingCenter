## 1. Źródła: włączenie i sposób na treść

- [x] 1.1 `NewsSource`: `enabled`, `body` (`Feed` | `GuardianApi` | `Page(hosts)` | `None`); lista startowa: 6 włączonych, 9 wyłączonych, zgodnie z proposal
- [x] 1.2 Pętla zbioru bierze tylko włączone; `declare_sources` tylko włączone
- [x] 1.3 Odczyty (`items_in_window`, `kept_items`, rachunek źródeł, `/news/sources`) zawężone do włączonych; testy: wyłączone nie wychodzi w oknie, w zachowanych ani w stanie, ponowne włączenie przywraca

## 2. Stan treści

- [x] 2.1 Migracja `0005`: `body_status`, `body_source`, `body_reason`, `body_attempts`, `body_next_at`, częściowy indeks na `pending`
- [x] 2.2 Stan przy insercie według `body` źródła (tabela w design.md, decyzja 2); porządkowanie przy starcie (`not_applicable` dla źródeł bez sposobu i starszych niż 3 dni)
- [x] 2.3 Store: wybór do dopełnienia (limit, najwyżej 2 na źródło, najnowsze najpierw), zapis treści, zapis porażki z odroczeniem 5 min / 30 min / 2 h i `failed` po trzeciej
- [x] 2.4 Testy `-m db`: stan przy insercie dla każdego rodzaju źródła, odroczenie i trzecia porażka, porządkowanie przy starcie, wybór respektuje limit na źródło

## 3. Pobieranie treści

- [x] 3.1 Sprawdzenie adresu: https, host z listy `Page(hosts)`, port 443, bez danych logowania; przekierowanie sprawdzane tą samą regułą, najwyżej jedno; strumień do 2 MB; testy jednostkowe odmowy (obcy host, http, przekierowanie poza źródło, userinfo)
- [x] 3.2 Ekstraktor `trafilatura` w wątku; odrzucenie wyciągu krótszego niż lead albo < 400 znaków; akapity zachowane; testy na zapisanych stronach (artykuł Iran International, strona przejściowa IRNA, strona `/photo/` Tehran Times) w `tests/social/fixtures/pages/`
- [x] 3.3 Klient Guardian API: ścieżka z `guid`, stały host, `show-fields=bodyText`; brak klucza i nierozwiązane `@Microsoft.KeyVault(` jako brak klucza z powodem; klucz nigdy w logu ani w `body_reason`; testy na atrapie HTTP
- [x] 3.4 Pętla `news-body`: takt 30 s, najwyżej 6 na przebieg, sekwencyjnie per host z odstępem 5 s, własny heartbeat; porażka nie przerywa przebiegu; testy pętli i test, że `serving` wydaje trzy heartbeaty
- [x] 3.5 `trafilatura` w `pyproject.toml` i `uv.lock`; `SOCIAL_GUARDIAN_API_KEY` w `config.py` i `.env.example`

## 4. Kontrakt

- [x] 4.1 `NewsItemOut`: `body_status`, `body_source`, `body_reason`; test, że stan dociera na drut
- [x] 4.2 `contract-sync`: terminal i pocket

## 5. Infrastruktura

- [x] 5.1 `infra/key-vault.tf`: sekret `guardian-api-key`; `infra/app-service.tf`: `SOCIAL_GUARDIAN_API_KEY` jako odwołanie do Key Vault; `terraform fmt` i `validate`

## 6. Ekrany

- [x] 6.1 Terminal: karta pokazuje pochodzenie treści, „pełny tekst przyjdzie” przy `pending`, powód przy `failed`/`not_applicable`; testy widoku (treść pobrana, w drodze, nie będzie)
- [x] 6.2 Pocket: to samo; testy

## 7. Zamknięcie

- [ ] 7.1 `social_data/README.md`: wyłączanie źródeł, skąd treść, reguła hostów, klucz Guardiana i pułapka nierozwiązanego sekretu
- [ ] 7.2 Workbench: `uv run pytest`, `ruff check .`, `pyright`; terminal i pocket: testy, `tsc`, `eslint`, `contract:check`; `terraform validate`
- [ ] 7.3 `openspec validate news-carries-the-whole-article --strict`
- [ ] 7.4 Po wdrożeniu: 6 źródeł w zestawieniu; ile newsów Iran International, Tehran Times, Middle East Eye i Guardiana ma `fetched`, a ile `failed` i z jakim powodem — wpisane do `review.md`
- [ ] 7.5 `review.md`
