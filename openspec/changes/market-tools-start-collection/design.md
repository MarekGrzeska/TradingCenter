## Context

Zbieranie pary rozpoczyna dziś tylko `POST /market/pairs`, osiągalne dla terminala, pocketu i aplikacji iOS. Claude Code
operatora sięga wyłącznie po powierzchnie MCP. Spec `market-data-tools` zakazywał narzędzia zapisującego wprost.

## Goals / Non-Goals

**Goals:** operator może z rozmowy rozpocząć zbieranie pary z wybraną głębokością historii.

**Non-Goals:** kasowanie pary, zatrzymanie zbierania, ponawianie zleceń, odczyt zleceń przez narzędzia. Postęp pobrania
widać w `list_tracked_pairs` (liczba świec) i `describe_coverage` (dokąd sięga historia).

## Decisions

**D1 — narzędzie w archiwum świec, nie na osobnej powierzchni operatora.** Rozważone: dołożenie go do
`/claude-code/mcp`. Odrzucone, bo tamta powierzchnia należy do assembly, a decyzja o zbieraniu jest regułą zapisu
archiwum: narzędzie poza pakietem musiałoby sięgnąć po jego REST przez `in_process` i powtórzyć jego odmowy. Polymarket
trzyma `track_event` u siebie z tego samego powodu.

**D2 — zespoły bez `track_pairs`.** Rozmowa jest operatorem, który prosi teraz; zespół działa z harmonogramu i
wyzwalaczy. Jedno głębokie pobranie to dziesiątki zapytań przez wspólną bramkę 10/s, więc zespół, który by je zamawiał
przy każdym przebiegu, zagłodziłby wykres operatora. Wzorzec jak w `strategies`: osobny serwer z listą dozwolonych
narzędzi, a nie filtr po adnotacji — lista mówi, co zespół dostaje, a nie tylko czego nie dostaje.

**D3 — jedna funkcja dla REST i narzędzia.** Trasa REST miała w sobie decyzję w całości (odmowy per para, synchronizacja
ingestu, kasowanie granicy historii przy głębszym żądaniu, plan i zlecenie). Druga kopia w narzędziu byłaby drugim
miejscem, w którym granica historii może się rozjechać — błąd, który już raz trzymał US100 na styczniu 2026.

## Risks / Trade-offs

- [Model dodaje pary bez prośby] → opis narzędzia mówi, że to decyzja operatora; sufit par (`MAX_TRACKED_PAIRS`) i tak
  odmawia głośno. Kasowanie nie istnieje, więc pomyłkę cofa operator w terminalu.
