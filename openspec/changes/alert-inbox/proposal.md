## Why

Push na iPhone niesie dziś tylko nazwę reguły i 150 znaków, a dotknięcie prowadzi na wykres albo artefakt. Pełna treść
alertu — streszczenie filmu z YouTube, raport zespołu, news — jest czytelna tylko w Telegramie. Żeby push mógł docelowo
zastąpić Telegram, każdy alert musi mieć w aplikacji swoje miejsce: jedną listę wszystkiego, o czym system operatora
powiadomił, z pełną treścią, do przewijania wstecz.

## What Changes

- W zakładce **Archiwa** aplikacji iOS nowy segment **„Alerty”** obok Polymarketu, Newsów, Sociali i Artefaktów: lista
  odpaleń reguł od najnowszego, z nazwą reguły, godziną i początkiem treści, przewijana wstecz bez końca. Tylko do odczytu:
  nic tu nie wysyła, nie zmienia reguły ani nie usuwa odpalenia.
- Dotknięcie pozycji otwiera **alert w całości**: pełny tekst, kiedy odpalił, którymi kanałami poszedł i z jakim skutkiem,
  oraz przycisk do miejsca, które alert wskazuje (wykres, artefakt), jeśli takie ma.
- **Push otwiera swój alert** w Archiwach zamiast wykresu czy artefaktu; wykres i artefakt są o jeden przycisk dalej.
  Alarm z „Otwórz” zachowuje się tak samo jak dotknięcie pushu.
- Lista pokazuje **każde odpalenie, niezależnie od kanału** — także to, które poszło tylko na Telegram albo tylko
  uruchomiło automatyzację.
- **Historia przeżywa usunięcie reguły**: odpalenie zapamiętuje nazwę reguły i swój link, a usunięcie reguły już go nie
  kasuje. **BREAKING** dla obietnicy narzędzia `delete_alert_rule` („removes a rule and its history”): odtąd usuwa regułę,
  historia zostaje w archiwum.
- Pakiet alertów dostaje trasę REST listy odpaleń (stronicowaną po czasie) i jednego odpalenia, tylko dla `admin` — tak jak
  dziś reguły; `viewer` segmentu „Alerty” nie widzi.

Poza zakresem (świadomie, kolejna zmiana): wiadomości agenta (`send_telegram_message`) i krok zespołu `telegram_report`
idą dziś do Telegrama z pominięciem alertów, więc w archiwum ich nie będzie, dopóki nie staną się zdarzeniami. Bez gwiazdki
„Zachowaj”, wyszukiwania i oznaczania przeczytanych — lista najpierw ma się sprawdzić. Terminal bez zmian.

## Capabilities

### New Capabilities

- `alerts-inbox`: lista odpaleń wszystkich reguł i jedno odpalenie w całości przez kontrakt pakietu alertów; odpalenie
  przeżywa usunięcie swojej reguły; push linkuje do swojego odpalenia.
- `ios-alert-inbox`: segment „Alerty” w Archiwach aplikacji, widok alertu i otwieranie go z pushu i z alarmu.

### Modified Capabilities

Brak. Usuwanie reguły z historią i link pushu nie mają dziś wymagań w `openspec/specs` (pakiet pushu nie był
zarchiwizowany jako spec), więc nowe zachowanie opisuje `alerts-inbox`.

## Impact

- `modules/workbench/alerts`: migracja (`fires.rule_name`, `fires.link`, klucz obcy `ON DELETE SET NULL`, indeks po
  `created_at`), `store.py`, nowy router, `contract.py`, `link_of` / `delivery.py`, opis `delete_alert_rule`.
- `modules/ios`: `archives/ArchivesScreen.tsx` (segment), nowy panel i widok alertu, `push/links.ts` i `PushBridge.tsx`,
  kontrakt alertów (`contract-sync`).
- Terminal: tylko przegenerowany kontrakt; ekranu nie dostaje.
- Baza: tabela `fires` ma dziś ~320 wierszy i 760 kB; lista to jedno zapytanie po indeksie z limitem, liczone na żądanie
  ekranu, nie w pętli (`db-cost-check` w zadaniach).
