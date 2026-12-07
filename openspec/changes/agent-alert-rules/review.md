## Verdict

Zrobione: agent rozmowy i Claude Code (`/alerts/mcp`) zakładają, zastępują, przełączają i usuwają każdą regułę tymi samymi
sprawdzeniami co formularz, a każdy taki zapis idzie operatorowi pushem. Zespoły dostają tylko odczyt i propozycję zmiany.
Pakiet strategii ma narzędzie `formula_value`: wartość formuły z ceny bieżącej, ze świecą w budowie jako ostatnim
punktem. Katalog alertów oferuje je regułom, a terminal i telefon pokazują formułę, znaczek „od agenta” i ostatnią
wartość z wiekiem, bez edytora formuły. Reguła może też obserwować cenę względem rysunku na wykresie (poziomu, strefy,
linii trendu) przez `drawing_distance` z pakietu `agent`. Takie reguły zakłada agent rozmowy, który czyta rysunki.

Świadomie niedokończone: zadanie 7.1, czyli przejście na żywo z dev stackiem i pushem na telefon. Lokalny `.env`
workbencha nie ma `ALERTS_DATABASE_URL`, `STRATEGIES_DATABASE_URL` ani kluczy APNs, więc oba pakiety nie są tam
montowane, a pushu nie da się doręczyć bez telefonu. To krok operatora po wdrożeniu (Gaps).

## Verified

Uruchomione 7 grudnia 2026 na gałęzi `feat/agent-alert-rules`, przed commitem:

- `modules/workbench`: `uv run pytest -q`: 3520 passed, 11 skipped (po dodaniu reguł na rysunkach). `-m db` dla `tests/agent tests/alerts tests/strategies tests/test_alert_tools.py`: 393 passed. `uv run pytest -q -m db`: 1534 passed, 7 skipped (przebieg sprzed dopisania trzech testów).
  Dopisane w przeglądzie testy (`test_live.py`, `test_clock.py`, `test_state_and_tools.py`): 40 passed (bez `db` i z `db`).
  `uv run ruff check .`: All checks passed. `uv run pyright`: 0 errors, 0 warnings.
- `modules/terminal`: `vitest run`: 87 plików, 1014 passed. `tsc -b --noEmit` i `eslint src`: bez uwag.
  `node scripts/contract.mjs check`: Every contract is up to date.
- `modules/ios`: `jest`: 28 zestawów, 149 passed. `tsc --noEmit` (to jest `pnpm lint`): bez uwag.
  `node scripts/contract.mjs check`: Every contract is up to date. Ostrzeżenie „A worker process has failed to exit
  gracefully” pojawia się też przy zestawach, których zmiana nie dotyka (`src/agent src/archives src/polymarket`), więc
  było już wcześniej.
- `modules/pocket`: `node scripts/contract.mjs check`: The contract is up to date.
- `openspec validate agent-alert-rules --strict`: Change 'agent-alert-rules' is valid.
- `db-cost-check` dla spojrzenia reguły z formułą: EXPLAIN i werdykt w `design.md` (Risks, „Koszt”). Wynik: C2, poniżej
  1% rdzenia przy 20 regułach co 30 s, bez osobnego minimum interwału. Odczyt rysunku dla `drawing_distance`:
  `Index Scan using chart_drawings_pkey`, poniżej 1 ms, C1 (`design.md`, D8).

## Findings

| Severity | Where | Finding | Status |
|---|---|---|---|
| Low | `modules/workbench/tests/alerts`, `strategies/test_live.py` | Trzy wymagania nie miały testu: zastąpienie reguły propozycją przez narzędzie z autorem `agent`, zachowanie `last_value` i jego chwili przy spojrzeniu bez liczby, odmowa nieznanej nazwy (`emaa`) w `formula_value` | FIXED w przeglądzie: `test_the_agent_replaces_an_operators_rule_with_a_proposal_and_is_its_last_author`, `test_a_look_that_reads_nothing_keeps_the_last_value_and_when_it_was_read`, `test_an_unknown_name_is_refused_with_the_name` |
| Low | `modules/terminal/src/alerts/present.ts` `inputFrom`, `modules/ios/src/alerts/form.ts` `inputFrom` | Gdy pakiet strategii zniknie z procesu, `formula_value` wypada z katalogu, a edycja reguły z formułą wysyła puste `arguments`. Pakiet odrzuca taki zapis z wadą `source.tool_name`, a reguła już wcześniej pokazuje tę wadę, więc nic się nie psuje po cichu. Operator może ją wyłączyć albo usunąć, ale nie zapisze zmian w innych polach, dopóki pakiet nie wróci | Zostaje: odmowa podaje powód, a obejście byłoby kodem dla stanu, którego operator nie powinien utrzymywać |
| Info | `openspec/changes/agent-alert-rules/design.md` | Plan zapowiadał osobne minimum interwału dla `formula_value` przy klasie powyżej C1. Wyszło C2, a minimum nie dodano | Zostaje: uzasadnione w werdykcie wyceny (sufit okna, poniżej 1% rdzenia) |

## Spec coverage

| Requirement / Scenario | Proven by |
|---|---|
| alerts-rules · Reguły zmienia operator i agent rozmowy, nigdy zespół · Agent zakłada regułę na prośbę operatora | `tests/alerts/test_state_and_tools.py::test_a_rule_the_agent_saved_is_the_agents_until_the_operator_writes_it` |
| · Agent zapisuje regułę z wadą | `test_state_and_tools.py::test_an_agents_rule_with_defects_is_refused_with_the_fields_the_form_would_get` |
| · Zespół szuka narzędzia zapisującego regułę | `test_state_and_tools.py::test_the_conversation_writes_rules_and_a_team_finds_no_tool_that_does` |
| · Usunięcie z niezgodną nazwą | `test_state_and_tools.py::test_a_rule_is_removed_only_under_its_own_name` |
| alerts-rules · Reguła mówi, kto ją założył i kto ją ostatnio zmienił · Operator poprawia regułę agenta | `test_state_and_tools.py::test_a_rule_the_agent_saved_is_the_agents_until_the_operator_writes_it` |
| alerts-rules · Zapis agenta jest zgłaszany operatorowi pushem · Agent zmienia próg | `test_state_and_tools.py::test_a_rule_the_agent_saved_is_the_agents_until_the_operator_writes_it` (push z tytułem i linkiem do reguły); treść `notice.DONE` dla zastąpienia nie ma osobnego testu |
| · Brak APNs | `test_state_and_tools.py::test_without_apns_the_agents_write_stands_and_says_the_operator_was_not_told` |
| alerts-rules · Zapis odrzuca regułę, która nie mogłaby zadziałać · Pole wyniku, które nie jest liczbą / Nieogłoszony typ zdarzenia | Scenariusze sprzed zmiany, bez zmian w treści. Pokrycie sprzed zmiany (`tests/alerts/test_validation.py`), nie odtwarzane |
| · Formuła, której narzędzie nie przyjmuje | `tests/alerts/test_rules_api.py::test_a_rule_whose_tool_refuses_to_be_read_is_refused_and_one_read_now_carries_its_value` (odmowa narzędzia odrzuca zapis) + `tests/strategies/test_live.py::test_an_unknown_name_is_refused_with_the_name` (`emaa` nazwane) |
| · Rynek zamknięty przy zapisie | `test_rules_api.py::test_a_tool_that_is_down_when_the_rule_is_saved_does_not_stop_the_save` (powód zamiast wartości) + `test_live.py::test_a_shut_market_answers_from_the_last_closed_bar` (wartość z ostatniej zamkniętej) |
| alerts-api · Rozmowa i Claude Code zapisują reguły narzędziami · Operator pyta, czemu nie dostał alertu | `test_state_and_tools.py::test_the_history_says_why_a_rule_was_quiet` |
| · Agent zastępuje regułę propozycją | `test_state_and_tools.py::test_the_agent_replaces_an_operators_rule_with_a_proposal_and_is_its_last_author` |
| alerts-api · Reguła na liście niesie autorów i ostatnią wartość · Wartość formuły na liście | `test_rules_api.py::test_a_rule_whose_tool_refuses_to_be_read_is_refused_and_one_read_now_carries_its_value` (REST: `last_value`, autorzy) + `tests/alerts/test_clock.py::test_a_look_that_reads_nothing_keeps_the_last_value_and_when_it_was_read` |
| alerts-api · Rozmowa może zapytać, co zmiana zrobiłaby z regułą · Operator prosi o podniesienie progu | `test_state_and_tools.py::test_a_change_is_proposed_to_the_conversation_and_no_rule_moves` |
| · Reguły nie ma | `test_state_and_tools.py::test_a_change_the_package_cannot_ask_for_comes_back_as_a_refusal_the_model_can_read` |
| alerts-drafts · Zdanie o cenie względem wskaźnika daje regułę z formułą · Odległość od EMA / Przecięcie dwóch średnich | `tests/alerts/test_drafts.py::test_the_model_learns_the_formula_language_only_where_the_formula_tool_is_offered` (wzorce w prompcie, wada bez pakietu) + `test_drafts.py::TestTheRoute::test_a_draft_whose_tool_refuses_to_be_read_says_so_as_a_defect`. Wybór modelu nie jest deterministyczny (Gaps) |
| strategies-tools · Wartość formuły z ceny bieżącej · Odległość od EMA w trakcie godziny | `test_live.py::test_an_indicator_is_asked_for_with_its_forming_period`, `test_live.py::test_the_last_point_is_the_forming_candle` |
| · Formuła logiczna | `test_live.py::test_two_averages_crossing_on_the_forming_bar`, `test_live.py::test_a_condition_is_one_or_zero` |
| · Formuła ze stanem transakcji | `test_live.py::test_trade_state_is_refused_where_it_was_written` |
| · Rynek zamknięty | `test_live.py::test_a_shut_market_answers_from_the_last_closed_bar` |
| strategies-tools · Powierzchnia narzędzi pakietu strategii (MODIFIED) | `tests/strategies/test_tools.py::test_the_surface_is_the_thirteen_tools_and_none_sets_costs`, `test_tools.py::test_the_tools_are_served_over_the_network_to_a_listed_caller_alone`. Scenariusze „Pakiet nieobecny”, „Nowy wskaźnik w katalogu”, „Odczyt usuniętego uruchomienia”, „Odczyt raportu nie niesie transakcji” są sprzed zmiany i bez zmian w treści; pokrycie sprzed zmiany, nie odtwarzane |
| strategies-tools · Zespoły dostają tylko narzędzia do odczytu · Narzędzia dla agenta zespołu | `test_tools.py::test_a_team_gets_the_three_that_read_and_nothing_that_writes` |
| · Pakiet nieobecny w zespołach | Scenariusz sprzed zmiany, pokrycie sprzed zmiany, nie odtwarzane |
| · Katalog alertów | `tests/test_alert_tools.py::test_from_the_strategies_a_rule_is_offered_a_formula_and_nothing_else`, `test_tools.py::test_a_notification_rule_may_read_a_formula_and_no_strategy` |
| strategies-language · Inny interwał i inny instrument · Wyższy interwał w środku jego świecy / Rynek drugiego instrumentu zamknięty | `tests/strategies/test_alignment.py::test_a_higher_resolution_in_the_middle_of_its_bar_reads_the_one_that_closed`, `test_alignment.py::test_a_closed_market_reads_its_last_bar_and_says_it_is_stale` |
| · Wyższy interwał w wartości na żywo | `test_live.py::test_another_resolution_is_read_with_its_own_forming_period` |
| market-data-indicators · Obliczenie obejmuje wyłącznie świece zamknięte · Bieżący okres | `tests/market/test_indicators_router.py::TestFormingCandle::test_without_a_forming_candle_the_answer_says_none_was_added` i testy sprzed zmiany w tym pliku |
| · Prośba o świecę w budowie | `test_indicators_router.py::TestFormingCandle::test_asked_for_the_forming_candle_ends_the_axis_on_it` |
| terminal-alerts · Lista pokazuje regułę agenta i wartość formuły · Reguła założona przez agenta | `modules/terminal/src/alerts/AlertsView.test.tsx` „marks the agent's rule, shows its formula and last value, and leaves the formula out of the form”; `present.test.ts` „marks only a rule the agent made or wrote last…” |
| · Wartość sprzed godziny | `present.test.ts` „says a last value older than ten intervals is not current” |
| agent-chart-drawings · Rysunek daje regule alertu odległość ceny · Odległość od poziomu | `tests/agent/test_drawing_distance.py::test_a_level_below_the_price_is_measured_in_points_and_percent` |
| · Cena w strefie | `test_drawing_distance.py::test_a_zone_is_zero_inside_and_measured_to_its_nearer_edge_outside` |
| · Linia trendu za swoim drugim punktem | `test_drawing_distance.py::test_a_trend_line_is_extended_past_its_second_point` |
| · Rysunek usunięty albo z innego instrumentu | `test_drawing_distance.py::test_a_drawing_that_is_gone_or_another_instruments_is_refused` (odmowa, którą próba odczytu przy zapisie zamienia w odrzucenie: `test_rules_api.py::test_a_rule_whose_tool_refuses_to_be_read_is_refused_and_one_read_now_carries_its_value`) |
| · Przebicie poziomu w górę | `test_drawing_distance.py::test_crossing_a_level_upwards_turns_above_from_zero_to_one` + odpalenie na przejściu z „nie” na „tak” sprzed zmiany (`tests/alerts/test_clock.py::test_a_price_that_crosses_fires_once_with_the_message_of_the_template`) |
| · (zgaszony rysunek, katalog, brak ceny, milczące archiwum) | `test_drawing_distance.py::test_the_catalogue_offers_the_distance_with_its_numbers_and_a_hidden_drawing_is_measured`, `test_drawing_distance.py::test_no_price_is_a_refusal_and_a_silent_archive_is_unavailable` |
| terminal-alerts · Reguła na rysunku | `modules/terminal/src/alerts/present.test.ts` „says the instrument, the drawing and what is measured”, „offers a drawing only to the rule that already reads one” |
| ios-alerts · Telefon pokazuje regułę agenta i wartość formuły · Push o nowej regule agenta (i reguła na rysunku: `src/alerts/form.test.ts` „says the instrument, the drawing and what is measured”, „never offers a drawing to a new rule”) | `modules/ios/src/signals/SignalsScreen.test.tsx` „opens the sheet of the rule a push about the agent's write names…”; `src/push/push.test.tsx` „opens the chart of an instrument…” (parsowanie `tradingcenter://alerts/rules/3`) |

## Gaps

- 7.1: przejście na żywo (agent zakłada „US100 H1 w 20 pkt od EMA 12”, push dociera, terminal pokazuje znaczek
  i wartość) czeka na operatora po wdrożeniu. Lokalnie brakuje baz alertów i strategii oraz APNs.
- alerts-drafts, oba scenariusze: testy dowodzą, że prompt zawiera wzorce formuł i że szkic przechodzi próbę odczytu.
  Nie dowodzą, że model wybierze dobrą formułę, bo odpowiedź modelu nie jest deterministyczna. Sprawdzi to 7.1 albo
  pierwsze użycie.
- Push o zastąpieniu reguły („Agent zmienił regułę”): ten sam kod co przy utworzeniu, ale bez osobnej asercji tytułu.
- Reguła na rysunku nie ma odległości w ATR. Formuła zna ATR, ale nie zna rysunków, więc to późniejsze rozszerzenie
  (`design.md`, D8).
- Szkic ze zdania nie zakłada reguł na rysunkach, bo nie zna ich identyfikatorów. Zakłada je agent rozmowy.
