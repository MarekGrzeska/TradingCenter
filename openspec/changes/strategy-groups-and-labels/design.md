## Context

Strategia to wiersz `strategies` (nazwa, data założenia, data archiwizacji) i niezmienne rewizje dokumentu. Instrument i
interwał są w dokumencie, autor jest na rewizji. Lista w terminalu grupuje po instrumencie i interwale po stronie
przeglądarki (`order.ts`), a `list_strategies` oddaje modelowi wszystkie strategie naraz. Motywacja: `proposal.md`.

## Goals / Non-Goals

**Goals:**

- Etykiety, które można zmieniać bez ruszania dokumentu, rewizji i licznika prób.
- Jedna lista, którą operator układa na kilka sposobów, i ta sama informacja dla agenta.
- Pochodzenie gotowe na strategie zakładane przez biegi automatyzacji (`strategy-lab`).

**Non-Goals:**

- Hierarchia grup, kolory, własne stany operatora.
- Ekran strategii w aplikacji iOS.
- Jakiekolwiek działanie wynikające ze stanu: `demo` i `live` niczego nie uruchamiają i niczego nie sprawdzają.
- Zapis etykiet przez biegi automatyzacji — to zmiana `strategy-lab`.

## Decisions

### 1. Etykiety na wierszu strategii, nie w dokumencie

Dokument jest niezmienną rewizją z hashem treści, a każda rewizja to powód, żeby backtest policzyć od nowa. Etykieta w
dokumencie oznaczałaby rewizję przy każdej zmianie stanu i fałszywą historię zmian reguł. Rozważone: sekcja `meta` w
dokumencie pomijana przy hashu — odrzucone, bo walidator odrzuca nieznane pola celowo, a wyjątek od hasha to drugi
sposób liczenia tożsamości dokumentu.

### 2. Stan to zamknięta lista siedmiu wartości

`new`, `research`, `watch`, `candidate`, `demo`, `live`, `rejected`. Zamknięta, bo terminal ma dla każdej nazwę i
miejsce w kolejności, a laboratorium klasyfikuje według tych samych słów. Rozważone: stan jako dowolny tekst —
odrzucone, bo po miesiącu byłyby „odrzucona”, „odrzucone” i „rejected” obok siebie. Dowolność zostaje w grupie i w
tagach.

### 3. Jedna grupa i wiele tagów zamiast samych tagów

Operator chce widzieć strategie „w grupach”: sekcja musi mieć jednego właściciela, inaczej ta sama strategia stoi w
trzech miejscach i liczniki sekcji nie sumują się do listy. Tagi niosą to, co przecina grupy (mechanizm, numer
hipotezy). Grupowanie po tagu jest dostępne, ale jawnie powiela strategię w sekcjach.

### 4. Grupy nie są osobnym bytem

Grupa jest tekstem na strategii; lista grup to wartości w użyciu. Bez tabeli grup nie ma pustych grup, zmiany nazwy
jako osobnej operacji ani sierot. Zmiana nazwy to ustawienie nowej grupy na zaznaczonych strategiach. Spójność nazw
trzyma podpowiedź w terminalu i lista grup w odpowiedzi `list_strategies`, wzorem `list_groups` w Polymarkecie.
Wielkość liter jest zachowana, ale porównanie jej nie rozróżnia, więc „FOMC” i „fomc” to ta sama grupa.

### 5. Grupowanie i sortowanie w przeglądarce, filtr także na serwerze

Terminal czyta całą listę jak dziś i układa ją sam: zmiana grupowania nie kosztuje żądania. Filtry na serwerze są dla
narzędzi, gdzie każda niepotrzebna pozycja to kontekst modelu. Rozważone: stronicowana lista z grupowaniem na serwerze
— odrzucone do czasu, aż lista przekroczy kilka tysięcy pozycji; kontrakt już dziś niesie filtry, więc przejście nie
zmieni jego kształtu.

### 6. Wynik ostatniego uruchomienia czytany przy liście

Sortowanie po wyniku wymaga jednej liczby na strategię. Lista dołącza główne liczby najnowszego zakończonego
uruchomienia zapytaniem po `runs (strategy_id, queued_at DESC)`. `db-cost-check` mierzy to przy 2 tys. strategii i
50 tys. uruchomień; jeśli zapytanie nie mieści się w klasie odczytu ekranu, wynik zostaje zapisany na wierszu
strategii w chwili zakończenia uruchomienia. Kontrakt jest w obu wariantach ten sam.

### 7. Jedna trasa etykiet dla jednej i wielu strategii

`POST /strategies/labels` z listą identyfikatorów i polami `group`, `status`, `add_tags`, `remove_tags`, wszystko albo
nic. Dodawanie i odejmowanie tagów zamiast podmiany listy, bo operacja „dodaj tag tym dwudziestu” nie może kasować
tagów, które już mają. To samo ciało ma narzędzie `label_strategy`.

### 8. Pochodzenie już teraz zna automatyzację

Wartość `automation` z nazwą i numerem biegu jest w kontrakcie od tej zmiany, choć żadna strategia jej jeszcze nie
dostanie. Dzięki temu `strategy-lab` nie zmienia kontraktu listy ani ekranu drugi raz.

## Risks / Trade-offs

- [`list_strategies` z domyślnym sufitem 100 zmienia odpowiedź dla zespołów, które czytały całość] → odpowiedź mówi, ile
  strategii pasuje i że lista jest ucięta; dziś strategii jest mniej niż sufit.
- [Etykiety zmieniane bez śladu] → świadomie: to opis, nie wynik. Licznik prób i rewizje zostają nietknięte.
- [Stan `demo` albo `live` rozminie się z tym, co naprawdę handluje zespół] → stan jest opisem operatora; ekran nie
  twierdzi, że strategia handluje, a specyfikacja zakazuje wiązania z nim jakiegokolwiek działania.

## Migration Plan

Jedna migracja w łańcuchu `strategies`: kolumny z wartościami domyślnymi (`status = new`, brak grupy, brak tagów) i
pochodzenie uzupełnione z autora rewizji 1. Wdrożenie bez kroku operatora. Wycofanie: poprzedni obraz ignoruje nowe
kolumny. Po wdrożeniu jednorazowe etykietowanie istniejących strategii przez agenta, zatwierdzone przez operatora.
