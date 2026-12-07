## MODIFIED Requirements

### Requirement: Sesja nie startuje przed narzędziami systemu

Po starcie serwera sesja MUST poczekać, aż workbench odpowie na publicznym adresie, zanim połączy serwery MCP — przez
ograniczony czas, po którym startuje i tak. Gdy kanał Telegram albo kanał czatu terminala sesji przestał działać,
MUST zostać połączony ponownie bez restartu sesji.

#### Scenario: Restart całego serwera

- **WHEN** wszystkie kontenery startują jednocześnie, a workbench odpowiada po 40 sekundach
- **THEN** sesja startuje po odpowiedzi workbencha i ma jego narzędzia

#### Scenario: Kanał Telegram nie wstał

- **WHEN** sesja działa dłużej niż pół minuty, a proces kanału Telegram albo kanału czatu terminala nie istnieje
- **THEN** w ciągu minuty kanał zostaje połączony ponownie

## ADDED Requirements

### Requirement: Sesja odbiera wiadomości z terminala i aplikacji iOS

Sesja agenta MUST mieć, obok kanału Telegram, kanał czatu terminala (`tc-chat`) z obrazu, który oddaje do sesji
wiadomości operatora wysłane w trybie Claude Code, z numerem rozmowy, i przyjmuje odpowiedź agenta do tej rozmowy.
Dialog Claude Code potwierdzający kanał spoza allowlisty MUST zostać potwierdzony bez operatora. Wiadomość z terminala
MUST liczyć się jako rozmowa operatora przy decyzji o pominięciu przeglądu o stałej porze.

#### Scenario: Wiadomość z terminala

- **WHEN** operator pisze w terminalu w trybie Claude Code
- **THEN** wiadomość pojawia się w sesji jako wiadomość kanału `tc-chat` z numerem rozmowy, a odpowiedź agenta wraca
  do tej rozmowy

#### Scenario: Przegląd po rozmowie w terminalu

- **WHEN** nadchodzi pora przeglądu, a operator pisał do agenta z terminala 20 minut wcześniej
- **THEN** przegląd jest pominięty
