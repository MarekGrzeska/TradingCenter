## Context

Stan po `automations-skills-artifacts` i `automations-in-the-app`: automatyzacja to skill, wejście, harmonogram, profil
narzędzi z zamkniętego zbioru i limit czasu (do 120 minut). Runner w kontenerze agenta wykonuje jeden bieg naraz jako
osobny proces Claude Code, z limitem tur wspólnym dla wszystkich (80). Bieg czyta strategie i waliduje dokument, ale
zapis i backtest są poza zbiorem. Powierzchnia `/strategies/mcp` nie odróżnia biegu od stałej sesji agenta: to ta sama
aplikacja. Artefakt jest stroną bez skryptów i nie da się go zmienić. Koniec biegu jest zdarzeniem, na które reguła
alertu może wysłać push albo uruchomić inną automatyzację. Motywacja i kształt nocy: `proposal.md` i
`docs/laboratorium-strategii-plan.html`.

## Goals / Non-Goals

**Goals:**

- Bieg może założyć strategię i ją przetestować, a serwer, nie skill, pilnuje granic.
- Operator steruje badaniami bez siadania do biurka; brak odpowiedzi niczego nie zatrzymuje.
- Mechanizmy są ogólne (pytania, limit tur, narzędzia badawcze), laboratorium jest ich pierwszym użytkownikiem.

**Non-Goals:**

- Ocena strategii przez silnik. Progi klasyfikacji są w skillu, silnik dalej tylko liczy.
- Jakiekolwiek zlecenie, sygnał dla zespołu albo zmiana stanu strategii na `demo` przez bieg.
- Powłoka w biegu i przesiew reguł poza silnikiem.
- Nowe źródła danych (wolumen, opcje, kalendarz). Laboratorium je tylko wskazuje.
- Rejestr badań jako tabela. Zaczyna jako artefakt (decyzja 9).

## Decisions

### 1. Dwa biegi na noc, a rozdział sieci od zapisu strategii jest regułą katalogu

Bieg koncepcji czyta internet i nie ma narzędzi badawczych. Bieg backtestów ma narzędzia badawcze i nie ma sieci. Zapis
automatyzacji odrzuca profil, który łączy jedno z drugim, więc rozdział nie zależy od tego, czy ktoś dobrze ułożył
listę narzędzi. Rozważone: jeden bieg na całość — odrzucone, bo tekst obcych i narzędzia zapisu spotkałyby się w jednym
kontekście, a limit czasu i tur trzeba by liczyć na dwie fazy naraz. Granica reguły: bieg backtestów czyta artefakt
biegu koncepcji, więc treść z internetu dociera do niego przetworzona; narzędzia badawcze nie mają jednak nic poza
strategiami i ich etykietami do zepsucia.

### 2. Narzędzia badawcze są nowymi narzędziami pakietu strategii, a bieg potwierdza pakiet automatyzacji

Trzy narzędzia (`automation_save_strategy`, `automation_run_backtest`, `automation_label_strategy`) przyjmują numer
biegu. Pakiet strategii pyta o ten bieg klienta, którego dostaje od montażu — tak jak pakiet alertów dostaje klienta
automatyzacji — i odmawia, gdy bieg nie trwa albo jego profil nie wymienia narzędzia. Rozważone:

- **Dopisać istniejące `save_strategy` i `run_backtest` do zbioru biegu** — jedna linia, ale serwer nie odróżnia wtedy
  biegu od stałej sesji: nie ma gdzie policzyć budżetu, nadać pochodzenia ani odmówić zmiany cudzej strategii.
  Odrzucone.
- **Pośrednik w pakiecie automatyzacji, który woła REST strategii** — pakiet automatyzacji musiałby powtarzać
  walidację, odmowy i kształt wyników strategii. Odrzucone: wiedza o strategiach zostaje w pakiecie strategii.

Gdy pakiet automatyzacji nie jest zamontowany, narzędzi badawczych nie ma.

### 3. Granice biegu liczy pakiet strategii, z własnych wierszy

Budżet na bieg (domyślnie 6 zapisów strategii i 12 backtestów, ustawienia pakietu) jest liczony po numerze biegu
zapisanym na rewizji i na uruchomieniu. Skill może kazać mniej, nigdy więcej. „Tylko własne strategie” to porównanie
pochodzenia strategii z nazwą automatyzacji biegu. Koszty zawsze z profilu instrumentu: narzędzie nie ma ani
parametru kosztów, ani wyłącznika.

### 4. Pytania są danymi pakietu automatyzacji, nie częścią strony

Artefakt jest bezwładny i niezmienny, więc formularz w nim nie zadziała, a odpowiedź nie miałaby gdzie zostać.
Rozważone: odpowiedzi jako notatka-artefakt zapisywana przez agenta na serwerze — działa bez kodu i służy pilotowi, ale
nie ma stanu „odebrane”, nie ma ekranu i zależy od tego, jak agent zrozumiał zdanie. Rozważone: pytania przez Telegram
— odrzucone, bo bieg nie ma kanałów i nie powinien ich mieć. Pytania należą do automatyzacji, a nie do skilla ani
artefaktu, więc skorzysta z nich każda automatyzacja.

### 5. Każde pytanie ma odpowiedź domyślną i wygasa

Bieg nigdy nie czeka. Pytanie bez odpowiedzi po 7 dniach wygasa i trafia do biegu raz, jako wygasłe, z tym, co bieg
sam zapowiedział. Wygaśnięcie jest liczone przy odczycie z daty pytania: bez zegara i bez zapytania na timerze.

### 6. Dostarczenie jest przypięte do biegu i utrwala je dopiero powodzenie

Odczyt oznacza odpowiedzi jako wzięte przez ten bieg; ponowny odczyt w tym samym biegu daje to samo. Gdy bieg kończy
się inaczej niż `completed`, oznaczenie znika i następny bieg dostaje je znowu. Rozważone: oznaczanie na stałe przy
odczycie — odrzucone, bo bieg ucięty limitem czasu zabierałby odpowiedzi operatora donikąd. Po utrwaleniu odpowiedzi
nie da się zmienić: artefakt następnej nocy mówi, co z nią zrobiono, i to ma zostać prawdą.

### 7. Odpowiedź w aplikacji iOS bez Face ID

Uruchomienie biegu i usunięcie artefaktu są za Face ID, bo kosztują albo niszczą. Odpowiedź na pytanie da się zmienić
do następnego biegu, nie rusza rachunku i ma być dana jednym dotknięciem z porannego powiadomienia. Wymaga roli
działań operatora, którą aplikacja już ma.

### 8. Limit tur jest polem automatyzacji

Domyślnie 80, sufit 400. Odbiór biegu niesie wartość, runner ją stosuje. Rozważone: podnieść `AUTOMATIONS_MAX_TURNS`
dla wszystkich — odrzucone, bo PSV ma zostać przy małym limicie, który łapie zapętlenie. Limit czasu (do 120 minut)
zostaje bez zmian; pilot pokaże, czy wystarcza.

### 9. Rejestr badań to artefakt HTML w kolekcji, przepisywany przez bieg

Bieg czyta najnowszy rejestr (`list_artifacts` z kolekcją, `limit=1`) i zapisuje następny. Zero kodu, stare wersje
zostają, a streszczenia nocnych artefaktów są drugim indeksem dla wyszukiwania. Rozważone: tabela hipotez z narzędziem
wyszukiwania — lepsza przy tysiącu wierszy, ale to nowy byt, zanim wiadomo, jakie pola są potrzebne. Próg przejścia:
rejestr powyżej 150 KB albo pierwsza noc, w której bieg powtórzy odrzucony kierunek, bo nie doczytał rejestru.

Wersja 1 (zasiew) była Markdownem; operator 14.12 uznał ją za mało czytelną na telefonie. Od wersji 2 rejestr jest
stroną HTML w stylu domu, a poprzednia wersja jest jej szablonem: te same sekcje, tabele i `id` każdego wiersza
(`H-…`, `D-…`, `A-…`), więc bieg policzy wiersze przed zapisem tak samo jak w Markdownie.

### 10. Drugi bieg uruchamia reguła alertu, nie druga pora w harmonogramie

Reguła na `automations.run.finished` z nazwą automatyzacji koncepcji i stanem `completed` uruchamia automatyzację
backtestów. Bieg backtestów nie rusza więc po nieudanych koncepcjach i nie czeka na sztywną porę. Mechanizm istnieje
od `automations-skills-artifacts`; ta zmiana go tylko używa.

### 11. Skille laboratorium żyją w repozytorium agenta i trafiają do magazynu skryptem

`modules/claude-agent/skills/lab-koncepcje` i `lab-backtesty`, wysyłane `scripts/skill_push.py`, jak `psv-us100`.
Protokół badań (hipoteza i kryterium przed testem, podział na okres budowy i kontrolny, budżet, klasyfikacja, licznik
prób) jest treścią skilla i podlega przeglądowi w PR, a nie wymaganiem systemu.

## Risks / Trade-offs

- [Ponad tysiąc prób rocznie da wyniki dobre przez przypadek] → protokół w skillu, licznik prób w każdym dokumencie,
  rosnący próg; bieg nie może ustawić stanu `demo` ani `live` (specyfikacja narzędzia etykiet).
- [Polecenie ukryte w stronie z internetu] → decyzja 1; żaden bieg nie ma narzędzi rachunku, Telegrama ani zespołów;
  zespół czyta sygnał wskazanej rewizji, więc nowa rewizja nie zmienia tego, co handluje.
- [Biegi nocne zjadają limity subskrypcji operatora] → pilot mierzy zużycie przed budową drugiego biegu; pory po
  północy; dzienny sufit biegów bez zmian.
- [Backtesty na jednym procesorze obok ingestu] → kolejka silnika liczy po jednym, limit 10 minut na uruchomienie,
  budżet 12 na bieg; `db-cost-check` dla odczytów danych przez nocny bieg.
- [Model gubi wiersze przy przepisywaniu rejestru] → poprzednie wersje zostają; skill każe dopisywać; próg przejścia na
  tabelę w decyzji 9.
- [Lista strategii rośnie o kilka pozycji co noc] → grupa `Laboratorium`, stan po backteście, odrzucone ukryte
  domyślnie (`strategy-groups-and-labels`).
- [Restart kontenera agenta o 04:00 ucina długi bieg] → pierwszy bieg o 00:30, drugi zaraz po nim; ucięty bieg kończy
  jako nieudany i zwalnia odpowiedzi operatora (decyzja 6).

## Migration Plan

1. **Pilot, bez wdrożenia**: skill `lab-koncepcje`, automatyzacja z harmonogramem, zasiany rejestr, reguła push.
   Odpowiedzi operatora jako notatka-artefakt zapisywana przez agenta na serwerze.
2. `strategy-groups-and-labels` wdrożona.
3. Wdrożenie tej zmiany: migracje w łańcuchach `automations` i `strategies` wykonuje proces; obraz agenta z nowym
   runnerem. Stary runner ignoruje limit tur z odbioru i stosuje 80, więc kolejność wdrożenia kontenerów nie ma
   znaczenia.
4. Skill `lab-backtesty`, druga automatyzacja i reguła łańcucha; skill koncepcji przechodzi z notatki na narzędzia
   pytań.

Wycofanie: wyłączenie obu automatyzacji zatrzymuje laboratorium bez wdrożenia. Poprzedni obraz workbencha nie zna
nowych tabel ani kolumn i ich nie rusza.

## Open Questions

- Progi klasyfikacji (odrzucona, do obserwacji, kandydat) — liczby w skillu, do zatwierdzenia przez operatora po
  pilocie. Nie zmieniają specyfikacji.
- Czy limit czasu 120 minut wystarcza biegowi backtestów — mierzy pierwszy tydzień po wdrożeniu; ewentualne
  podniesienie sufitu to osobna, mała zmiana.
