## ADDED Requirements

### Requirement: Claude Code na serwerze jest trybem rozmowy

Katalog modeli rozmowy MUST zawierać pozycję `claude-code` oznaczoną `engine` = `claude_code`; każda pozycja modelu
API MUST mieć `engine` = `api`. Pozycja `claude-code` MUST mieć `available` prawdziwe wtedy i tylko wtedy, gdy kanał
agenta na serwerze pytał o wiadomości w ciągu ostatnich 90 sekund; modele API MUST mieć `available` prawdziwe.
Sesję MUST dać się utworzyć na `claude-code` i przełączyć na niego oraz z niego tą samą trasą, którą zmienia się
model, w dowolnym momencie rozmowy.

#### Scenario: Katalog z kanałem połączonym

- **WHEN** kanał agenta pytał o wiadomości 20 sekund temu, a terminal czyta katalog modeli
- **THEN** katalog zawiera `claude-code` z `engine` = `claude_code` i `available` prawdziwym

#### Scenario: Przełączenie w trakcie rozmowy

- **WHEN** operator w rozmowie prowadzonej na modelu API przełącza ją na `claude-code`, a potem z powrotem
- **THEN** obie zmiany się udają, a transkrypt zawiera odpowiedzi obu agentów w kolejności

### Requirement: Wiadomość w trybie Claude Code czeka na kanał agenta, nie na OpenAI

Wiadomość operatora w sesji na `claude-code` MUST zostać zapisana w transkrypcie przed czymkolwiek innym i oznaczona do
doręczenia; MUST NOT wywoływać modelu API ani zapisywać kosztu. Strumień odpowiedzi tej samej trasy MUST oddawać każdą
odpowiedź agenta zdarzeniem `fragment` i kończyć się `complete` po odpowiedzi oznaczonej jako końcowa. Wiadomość
nieodebrana przez kanał w ciągu minuty, albo wysłana, gdy kanał nie jest połączony, MUST zostać wycofana i nigdy
później doręczona, a strumień MUST zakończyć się błędem nazywającym przyczynę. Stop operatora MUST wycofać wiadomość
jeszcze niedoręczoną i zakończyć strumień. Odpowiedź agenta, która przyjdzie po zamknięciu strumienia, MUST trafić do
transkryptu.

#### Scenario: Odpowiedź Claude Code

- **WHEN** operator wysyła wiadomość w sesji na `claude-code`, kanał ją odbiera, a agent odpowiada odpowiedzią końcową
- **THEN** strumień oddaje jej tekst i kończy się `complete`, a transkrypt ma odpowiedź z `model_id` = `claude-code`

#### Scenario: Agent na serwerze nie działa

- **WHEN** operator wysyła wiadomość w sesji na `claude-code`, a kanał nie pytał o wiadomości od kilku minut
- **THEN** strumień kończy się błędem mówiącym, że Claude Code na serwerze nie jest połączony, a wiadomość nie zostaje
  doręczona po jego powrocie

#### Scenario: Brak kosztu

- **WHEN** agent odpowiada w sesji na `claude-code`
- **THEN** w rozliczeniu kosztów rozmowy nie przybywa żadnego wpisu

### Requirement: Kanał agenta odbiera tylko wiadomości swojego operatora, przez powierzchnię narzędzi

Workbench MUST publikować narzędzia kanału pod `/claude-code/mcp`, za rekordem wołających narzędzi; trasy REST
procesu MUST NOT ich udostępniać. Narzędzie oczekiwania MUST oddawać wyłącznie wiadomości z sesji należących do osoby,
w której imieniu woła token, i oznaczać je jako doręczone w tej samej operacji; oddana raz wiadomość MUST NOT zostać
oddana ponownie. Narzędzie odpowiedzi MUST odmówić dla sesji nieistniejącej albo cudzej, nieodróżnialnie. Gdy ostatnia
odpowiedź w sesji nie pochodzi od Claude Code, doręczenie MUST nieść do 10 wcześniejszych wiadomości rozmowy jako
kontekst.

#### Scenario: Aplikacja terminala woła powierzchnię kanału

- **WHEN** żądanie z tokenem aplikacji terminala trafia do `/claude-code/mcp`
- **THEN** dostaje 403

#### Scenario: Odpowiedź do cudzej sesji

- **WHEN** kanał woła odpowiedź z numerem sesji innej osoby
- **THEN** narzędzie odmawia tak samo jak dla sesji nieistniejącej, a nic nie trafia do transkryptu

#### Scenario: Przełączenie z modelu API

- **WHEN** operator przełącza rozmowę z modelu API na `claude-code` i wysyła wiadomość
- **THEN** doręczenie zawiera wcześniejsze wiadomości tej rozmowy

### Requirement: Terminal i aplikacja iOS przełączają tryb przy polu wiadomości

Terminal i aplikacja iOS MUST pokazywać przy polu wiadomości przełącznik między trybem API a trybem Claude Code. W
trybie Claude Code MUST NOT pokazywać wyboru modelu i MUST pokazywać, czy agent na serwerze jest połączony. Przełącznik
MUST zmieniać model bieżącej rozmowy (albo tej, która powstanie z pierwszą wiadomością); powrót do trybu API MUST
przywracać model API wybrany wcześniej, a bez wcześniejszego — pierwszy z katalogu.

#### Scenario: Przełączenie na Claude Code w terminalu

- **WHEN** operator wybiera w panelu agenta tryb Claude Code
- **THEN** wybór modelu znika, panel pokazuje stan połączenia, a następna wiadomość idzie do Claude Code

#### Scenario: Powrót do API

- **WHEN** operator wraca w aplikacji iOS z trybu Claude Code do API
- **THEN** rozmowa wraca na model API wybrany przed przełączeniem
