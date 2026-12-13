## Why

Operator prowadzi archiwum coraz częściej z rozmowy z Claude Code, a nie z terminala. Prośba „dodaj S&P 500 w siedmiu
interwałach i pobierz najdłuższą historię" kończy się dziś odpowiedzią, że narzędzia archiwum tylko czytają, a
`POST /market/pairs` przyjmuje wyłącznie terminal, pocket i aplikację iOS — Claude Code dostaje 401. Decyzja należy do
operatora i on ją właśnie wypowiada; brakuje tylko drogi, którą mógłby ją przekazać poza terminalem.

Archiwum Polymarketu ma taką drogę od początku (`track_event`), więc nie jest to nowy rodzaj uprawnienia, tylko to
samo uprawnienie po stronie świec.

## What Changes

- Archiwum świec publikuje jedno narzędzie zapisujące, `track_pairs`: rozpoczyna zbieranie jednego symbolu w jednej lub
  kilku rozdzielczościach, opcjonalnie od wskazanego momentu (moment wcześniejszy niż historia dostawcy znaczy
  „wszystko, co jest"). Jedna decyzja, jedno zlecenie pobrania historii — dokładnie to, co robi `POST /pairs`.
- Narzędzie i trasa REST idą jedną drogą w kodzie (`market_data/take_on.py`), żeby oba wejścia nie rozjechały się w
  odmowach, w sprawdzaniu granicy historii ani w tworzeniu zlecenia.
- Kasowanie pary zostaje w terminalu. Żadne narzędzie nie kasuje danych ani nie przestaje zbierać pary.
- Zespoły dostają osobny serwer archiwum bez `track_pairs` — harmonogram nie może sam zamawiać głębokich pobrań, które
  zjadają wspólny limit zapytań do capital.com. Rozmowa w aplikacji i Claude Code operatora dostają pełny zestaw.
- Reguły alertów już dziś odfiltrowują narzędzia bez `readOnlyHint`, więc nic się tam nie zmienia.

## Capabilities

### New Capabilities

### Modified Capabilities

- `market-data-tools`: wymaganie „Zestaw narzędzi wyłącznie czyta" zastąpione wymaganiem o jednym narzędziu
  zapisującym, które tylko rozpoczyna zbieranie; nowe wymaganie o tym, kto je dostaje.
- `market-data-caller-access`: scenariusz „Wołający narzędzi sięga po zapis" zawężony do tras REST — powierzchnia
  narzędziowa ma teraz własną, węższą drogę rozpoczęcia zbierania.

## Impact

- `modules/workbench/market_data`: `take_on.py` (nowy), `routers/pairs.py` (woła `take_on`), `tools/pairs.py`
  (`track_pairs`), `tools/_shared.py` (adnotacja zapisu, `ToolContext` sięga po ingest i job runner), `mcp_app.py`
  (instrukcje, `build_team_server`), `app.py`.
- `modules/workbench/workbench/app.py`: zespoły dostają `team_mcp_server` archiwum zamiast pełnego.
- Kontrakt REST (`contract.py`) się nie zmienia — bez regeneracji w terminalu.
- `tasks.md` pominięte: lista byłaby krótsza niż sekcja Impact powyżej. `review.md` pominięte: testy mówią same za
  siebie.
