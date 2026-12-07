## ADDED Requirements

### Requirement: Kanał czatu sięga po workbench tylko przez krawędź

Kanał czatu terminala MUST sięgać po workbench wyłącznie pod publicznym adresem API, przez krawędź, z tokenem agenta
pobranym tym samym helperem co serwery MCP sesji, i MUST NOT dostawać żadnego sekretu systemu ani otwierać portu.
Narzędzie odpowiedzi kanału MUST być dozwolone w ustawieniach sesji; zapis na rachunku MUST pozostać rządzony
wyłącznie przełącznikami zapisu agenta, bez względu na to, którym kanałem przyszła prośba.

#### Scenario: Konfiguracja kanału

- **WHEN** czytana jest wyrenderowana konfiguracja serwerów MCP sesji
- **THEN** kanał czatu wskazuje `https://<API_HOST>/claude-code/mcp` i helper tokenu, bez żadnego klucza

#### Scenario: Prośba o zlecenie z terminala przy zapisie wyłączonym

- **WHEN** operator prosi w trybie Claude Code o otwarcie pozycji, a `AGENT_ACCOUNT_WRITES` nie jest `on`
- **THEN** narzędzie zlecenia jest dla sesji zabronione, jak dla prośby z Telegrama
