## 1. Workbench

- [x] 1.1 Migracja `0015`: `messages.relay` z indeksem częściowym na `pending`
- [x] 1.2 Magazyn doręczeń i przekaźnik w pamięci (`agent/claude_code.py`)
- [x] 1.3 Katalog z `engine` i `available`; tworzenie i przełączanie sesji na `claude-code`
- [x] 1.4 Trasa wysyłki w trybie Claude Code: kolejka, czekanie, wycofanie, stop
- [x] 1.5 Powierzchnia `/claude-code/mcp` (`wait_for_operator_messages`, `reply`) i montaż
- [x] 1.6 Testy: domena przekaźnika, trasa, powierzchnia (odmowa cudzej sesji, doręczenie raz)

## 2. Kontrakty i klienci

- [x] 2.1 `contract-sync`: terminal, pocket, iOS
- [x] 2.2 Terminal: przełącznik trybu, stan połączenia, testy
- [x] 2.3 iOS: przełącznik trybu, stan połączenia, testy

## 3. Agent na serwerze

- [x] 3.1 Kanał `tc-chat` w bun (`modules/claude-agent/channel`)
- [x] 3.2 `render.py`: serwer kanału w `.mcp.json`, narzędzie odpowiedzi dozwolone
- [x] 3.3 `entrypoint.sh`: kanał deweloperski i potwierdzenie dialogu; watchdog obu kanałów
- [x] 3.4 `checkin.py`: wiadomość z terminala jako aktywność operatora
- [x] 3.5 `CLAUDE.md` agenta, README, Dockerfile, testy

## 4. Zamknięcie

- [x] 4.1 `openspec validate chat-claude-code-engine --strict`
- [x] 4.2 Dokumentacja: README workbencha, README agenta, `CLAUDE.md`

## 5. Stały tryb rozmowy (dopisane 8.12.2026)

- [x] 5.1 `SessionOut.engine` wyprowadzany z modelu sesji; `PATCH /sessions/{id}` odrzuca zmianę między trybami (409); test obu kierunków
- [x] 5.2 `contract-sync`: terminal, pocket, iOS
- [x] 5.3 Terminal: przełącznik tylko dla nowej rozmowy, znaczek trybu na liście rozmów, testy
- [x] 5.4 iOS: to samo w aplikacji, testy
- [x] 5.5 README workbencha; `openspec validate chat-claude-code-engine --strict`
