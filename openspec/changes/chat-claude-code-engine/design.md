## Context

Kontener agenta nie ma portu, sieci wewnętrznej ani sekretu systemu (`claude-agent-access`); sięga po workbench tylko
przez Caddy, jako własna aplikacja z delegowanym tokenem operatora. Rozmowa workbencha to sesje i transkrypt w bazie
`agent`, tura jako strumień SSE z `POST /sessions/{id}/messages`. Claude Code przyjmuje wiadomości z zewnątrz przez
„kanał”: serwer MCP z możliwością `claude/channel`, który wysyła `notifications/claude/channel`, a odpowiedzi dostaje
wywołaniem własnego narzędzia.

## Goals / Non-Goals

**Goals:** jeden czat w terminalu i iOS, przełączany między modelem API a Claude Code na serwerze, bez nowej drogi
do kontenera agenta i bez nowego sekretu.

**Non-Goals:** strumieniowanie tokenów Claude Code i pokazywanie jego wywołań narzędzi (kanał oddaje tylko tekst);
przerywanie pracy sesji Claude Code ze stopu w terminalu; osobna sesja Claude Code na każdą rozmowę (sesja jest
jedna, wspólna z Telegramem); pocket.

## Decisions

1. **Claude Code jako pozycja katalogu, nie osobny czat.** Sesja ma dalej jedno `current_model_id`; `claude-code` to
   wartość spoza katalogu OpenAI, rozpoznawana przed nim. Dzięki temu przełączanie w trakcie rozmowy, lista rozmów,
   tytuły, usuwanie i strumień działają bez zmian w kliencie poza przełącznikiem. Alternatywa — kolumna `engine` w
   `sessions` — dublowałaby fakt, który `current_model_id` już niesie. Odpowiedź agenta ma `model_id` i
   `prompt_version` = `claude-code`: ograniczenie `messages_model_fields_match_role` zostaje bez zmian.
2. **Kanał woła workbench, nie odwrotnie.** Agent długo czeka (≤ 25 s) narzędziem MCP na powierzchni
   `/claude-code/mcp`, przez krawędź, z tym samym tokenem co do innych powierzchni. Port w kontenerze agenta
   złamałby jego wymaganie dostępu; Telegram jako pośrednik odpada, bo bot nie pisze do bota. MCP, a nie REST:
   powierzchnia z rekordem samych narzędzi już istnieje (`tool_surface.py`) i wpuszcza dokładnie wołających narzędzi.
3. **Kolejka w bazie, sygnał w pamięci.** `messages.relay` (`pending` · `delivered` · `expired`, `NULL` poza trybem
   Claude Code) jest prawdą o doręczeniu; zdarzenia `asyncio` w jednym procesie workbencha budzą czekających
   (ten proces ma jednego workera, jak rejestr `running_turns`). Długie czekanie robi jedno zapytanie po indeksie
   częściowym na przebudzenie albo co 25 s — C1, nikt nie patrzy, raz na 25 s.
4. **Doręczenie najwyżej raz.** Wiadomość oddana kanałowi jest `delivered` w tej samej instrukcji, którą jest
   czytana. Zgubiona między workbenchem a sesją — ginie, a operator widzi brak odpowiedzi; dwukrotne doręczenie
   polecenia zmieniającego rachunek byłoby gorsze.
5. **Minuta na odbiór, 20 minut na odpowiedź.** Niedoręczona po minucie (albo przy kanale niewidzianym od 90 s) jest
   `expired` — nie doczeka się sesji, która wstanie za godzinę z nieaktualnym poleceniem. Odpowiedź, która przyjdzie
   po zamknięciu strumienia, i tak trafia do transkryptu.
6. **Kontekst przy przełączeniu.** Gdy ostatnia odpowiedź w sesji nie jest od Claude Code, doręczenie niesie do 10
   wcześniejszych wiadomości (każda do 2000 znaków), żeby agent wiedział, o czym rozmowa była.
7. **Zgoda na kanał deweloperski.** Kanał spoza allowlisty wymaga `--dangerously-load-development-channels
   server:tc-chat` i potwierdzenia w dialogu. Entrypoint czyta panel tmux przez minutę po starcie i potwierdza
   dialog, gdy wybrana jest opcja „local development”; zgoda serwera z `.mcp.json` jest już wpisywana w
   `enabledMcpjsonServers`.

8. **Tryb jest stały dla rozmowy (8.12.2026).** Pierwsza wersja pozwalała przełączać w trakcie; w użyciu rozmowy
   prowadzone na zmianę okazały się mylące — żaden z agentów nie zna całości, a kontekst z decyzji 6 to tylko dziesięć
   uciętych wiadomości w jedną stronę. `engine` sesji jest wyprowadzany z `current_model_id` (bez kolumny i migracji,
   jak w decyzji 1), a `PATCH /sessions/{id}` odpowiada 409, gdy nowy model należy do drugiego trybu. Blokada jest w
   workbenchu, nie tylko w przełączniku: klient sprzed zmiany też jej nie obejdzie. Rozmowy przełączone wcześniej
   zostają w trybie, w którym są dziś; decyzja 6 obsługuje już tylko je.

## Risks / Trade-offs

- Dialog Claude Code zmieni treść w nowej wersji → potwierdzenie nie zadziała, kanał nie wstanie, a terminal pokaże
  Claude Code jako niepołączony. Wersja jest przypięta; po aktualizacji sprawdzić.
- Sesja wspólna z Telegramem: wątki z terminala i z telefonu mieszają się w kontekście agenta. Atrybut `session_id`
  pozwala mu odpowiadać we właściwe miejsce.
- Brak streamingu: odpowiedź przychodzi w całości, po pracy agenta — interfejs mówi „Claude Code pracuje…”.
