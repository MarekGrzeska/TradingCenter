## Why

Operator ma dziś dwóch agentów, do których pisze w dwóch miejscach: rozmowę workbencha w terminalu i aplikacji iOS
(model OpenAI, płatne tokeny, narzędzia jako funkcje procesu) oraz Claude Code na serwerze (`modules/claude-agent`,
subskrypcja, te same powierzchnie narzędziowe przez krawędź), osiągalny tylko z Telegrama i Remote Control. Do Claude
Code nie da się napisać z okna, w którym operator patrzy na wykres, a do rozmowy workbencha — poprosić o coś, co lepiej
zrobi agent z siecią i skillami. Chce jednego czatu, w którym przełącza tryb.

## What Changes

- Katalog modeli rozmowy (`GET /models`) dostaje pozycję `claude-code` z polem `engine` = `claude_code` (modele API
  mają `engine` = `api`) i polem `available` mówiącym, czy kanał agenta na serwerze jest teraz połączony. Sesję
  tworzy się na nim tą samą trasą co na każdy model. Tryb jest stały dla rozmowy: sesja niesie `engine`, a zmiana
  modelu, która przeniosłaby ją do drugiego trybu, jest odrzucana (dopisane 8.12.2026, po pierwszym tygodniu użycia).
- Wiadomość operatora w sesji na `claude-code` nie idzie do OpenAI: trafia do transkryptu oznaczona do doręczenia,
  a strumień SSE tej samej trasy czeka na odpowiedzi agenta i oddaje je zdarzeniami `fragment`, kończąc `complete`
  po odpowiedzi końcowej. Nic nie jest liczone w kosztach — subskrypcja nie ma ceny za token.
- Wiadomość nieodebrana przez kanał w ciągu minuty (albo przy kanale niepołączonym) jest wycofana i strumień kończy
  się błędem nazywającym przyczynę; nie zostanie doręczona później. Stop operatora wycofuje niedoręczoną i kończy
  czekanie (sesji Claude Code nie przerywa).
- Nowa powierzchnia narzędziowa workbencha `/claude-code/mcp`, tylko dla wołających narzędzi
  (`TOOL_CALLER_APPLICATION_IDS`): `wait_for_operator_messages` (długie czekanie na wiadomości operatora, który
  woła) i `reply` (odpowiedź do sesji, z flagą końcowej). Pierwsza wiadomość po przełączeniu z modelu API niesie
  ostatnie wiadomości rozmowy jako kontekst.
- `modules/claude-agent` dostaje własny kanał Claude Code (`tc-chat`, serwer MCP w bun z obrazu): woła tę
  powierzchnię przez Caddy z tokenem agenta i wpycha wiadomości do sesji jako
  `<channel source="tc-chat" session_id=… message_id=…>`. Sesja jest jedna, wspólna z Telegramem.
- Terminal i aplikacja iOS: przełącznik „API · Claude Code” przy polu wiadomości; w trybie Claude Code bez wyboru
  modelu, ze stanem połączenia. Przełącznik wybiera tryb nowej rozmowy; w istniejącej jest zablokowany, a lista
  rozmów oznacza tryb każdej.

## Capabilities

### New Capabilities

- `agent-claude-code`: rozmowa workbencha z Claude Code na serwerze — tryb sesji, kolejka doręczeń, powierzchnia
  przekaźnika, przełącznik w terminalu i aplikacji iOS.

### Modified Capabilities

- `claude-agent-runtime`: drugi kanał sesji (`tc-chat`) obok Telegrama, jego watchdog i zgoda na kanał deweloperski.
- `claude-agent-access`: narzędzie odpowiedzi kanału dozwolone; kanał sięga po workbench tylko przez krawędź.

## Impact

- Workbench: `agent/` (migracja `0015`, magazyn doręczeń, przekaźnik w pamięci procesu, trasa wysyłki, katalog),
  `workbench/claude_code_tools.py` i montaż pod `/claude-code`. Kontrakt rozmowy: `ModelOut.engine`,
  `ModelOut.available` — `contract-sync` dla terminala, pocketu i iOS.
- `modules/claude-agent`: `channel/` (bun, `@modelcontextprotocol/sdk`), `render.py`, `entrypoint.sh`,
  `channel-watchdog.sh`, ustawienia uprawnień, `CLAUDE.md`, `checkin.py` (wiadomość z terminala to też „operator
  właśnie rozmawia”), Dockerfile.
- Terminal (`modules/terminal/src/agent`) i iOS (`modules/ios/src/agent`): przełącznik trybu. Pocket bez zmian
  zachowania — tylko kontrakt.
- Bez nowych sekretów, ustawień i rejestracji Entra: aplikacja agenta jest już na liście wołających narzędzi, Caddy
  już przepuszcza `/<prefiks>/mcp` do workbencha. Bez nowej sieci i portu dla kontenera agenta — zasada „jeden proces
  na granicę bezpieczeństwa” nie jest naruszona: agent sięga po workbench przez opublikowany kontrakt (MCP), jak dziś.
- Ryzyko: kanał spoza allowlisty Anthropic wymaga `--dangerously-load-development-channels` i jednorazowego
  potwierdzenia w tmux; entrypoint potwierdza je sam (jak watchdog Telegrama). Kanały są w podglądzie badawczym —
  aktualizacja Claude Code jest świadomą przebudową obrazu, jak dziś.
