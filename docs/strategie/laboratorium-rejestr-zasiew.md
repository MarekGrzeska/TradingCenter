# Rejestr badań laboratorium

Wersja 1 · zasiew 14.12.2026 z `docs/strategie/` i list odrzuconych kierunków z badań 25.10–12.12.2026.

Pamięć laboratorium między nocami. Bieg czyta najnowszą wersję na początku i zapisuje następną na końcu. **Dopisuje się,
nie redaguje**: wiersz hipotezy zmienia tylko kolumnę „Stan” i „Wynik”, nigdy nie znika. Poprzednie wersje zostają w
kolekcji `laboratorium-rejestr`.

## Liczniki

| Licznik | Wartość |
|---|---|
| Próby laboratorium (przebiegi silnika zleconych przez bieg) | 0 |
| Próby w całym systemie przy zasiewie (suma `trials` 74 strategii) | 177 |
| Hipotezy w rejestrze | 46 |
| Ostatni numer hipotezy | H-046 |

Stany: `otwarta` (nie testowana w silniku) · `w badaniu` · `do obserwacji` (wynik dodatni, czeka na dane spoza próby) ·
`kandydat` · `zamrożona` (bez nowych rewizji do nowych danych) · `odrzucona` · `zablokowana` (numer `D-…` albo `A-…`).

Kierunek `odrzucona` wraca tylko z nowym argumentem (nowe dane, inny mechanizm) albo na polecenie operatora — i wtedy
jako nowa hipoteza z odwołaniem do starej.

## Hipotezy

### Działa albo czeka na dane spoza próby

| ID | Hipoteza | Instrument · interwał | Strategie | Wynik (silnik, koszty brokera) | Stan | Źródło |
|---|---|---|---|---|---|---|
| H-001 | Otwarcie NY względem EMA12 („strategia 6”), wyjście 14:00 ET | US100 M5 | #2–#6, #20, #21 | rdzeń wszystkich złożeń | do obserwacji | strategie-us100-propozycje.html |
| H-002 | Strategia 6 bez shortów po spadkowej sesji NY | US100 M5 | #34 | Sharpe 2,23, DD 16% (2024–26); filtr wybrany post hoc | do obserwacji · przebieg od 2026-12-07 w maju 2027 | strategie-zaleznosci-miedzy-dniami.html |
| H-003 | Słabe zamknięcie sesji NY (IBS sesji) → odbicie w nocy i przez 1–5 dni | US100 H1/M5/D1 | #30, #31, #32, #69, #70, #72 | działa; decyzja 16:00 ET, nie doba CFD | do obserwacji | strategie-ibs-i-top3.html |
| H-004 | Noc 18:00→10:00 ET po słabym zamknięciu w korekcie, noce pon–śr | US100 H1 | #33 rew. 3 | filtr dni i SMA50 wybrane post hoc | do obserwacji · okno od 2026-10-28 | strategie-zaleznosci-miedzy-dniami.html |
| H-005 | Poniedziałek long od otwarcia Londynu do 15:55 ET | US100 M5/H1 | #40, #41, #51 | Sharpe ~1,67 (2024–26); na H1 efekt dopiero od 2023, 2018 −42…−63%, 2022 −23…−31% | do obserwacji | strategie-zaleznosci-miedzy-dniami.html |
| H-006 | Odbicie po mocnym spadku tylko w pon–wt | US100 H1 | #38 | Sharpe 1,39; w śr–pt nie działa | do obserwacji | strategie-zaleznosci-miedzy-dniami.html |
| H-007 | Poranek europejski 2:00→10:00 ET poza progiem gra sesję NY do 15:55 | US100 M5 | #45 | próg 0,5 ATR Sharpe 1,16; 0,2 → 0,94 przy 432 transakcjach; każdy rok dodatni | do obserwacji | strategie-nowe-kierunki.html |
| H-008 | Składanie nienakładających się nóg w jeden dokument | US100 M5 | #51, #53, #55, #56, #58, #66–#68, #73 | #58: Sharpe 2,71, 266%/r, DD 33%; każdy element wybrany po obejrzeniu danych | zamrożona · rada 31.10 | strategie-nowe-kierunki.html, rada-us100-obrady.html |
| H-009 | FOMC: koniec konferencji 15:15 → 16:00 spada | US100 M5 | #59 | Sharpe ~1,07–1,19 | do obserwacji · posiedzenia od 28.10 | strategie-fomc.html |
| H-010 | FOMC: spadek po decyzji odkupywany (D+2 pod ceną z 13:55 → long do D+10) | US100 M5 | #60, #61, #63 | #61 Sharpe 1,24 przy 10 transakcjach, wrażliwy na długość trzymania; kontrola na zwykłych spadkach różni się o ~1 SE | do obserwacji | strategie-fomc.html |
| H-011 | Kontra do ruchu 13:45–14:45, wyjście 15:55 (K1) | US100 M5 | #74 | Sharpe 1,29, 754 transakcje, każdy rok dodatni; poniżej 95. percentyla losowych wejść | do obserwacji · bez strojenia `k`/`tol` | us100-strategie-m5-m15-2026-12.html |
| H-012 | Pierwsze cofnięcie do średniej sesji w dniu jednostronnym (K4) | US100 M5 | #75 | Sharpe 0,73, 214 transakcji; bez 5 najlepszych 10% z 48% | do obserwacji | us100-strategie-m5-m15-2026-12.html |
| H-013 | Od niedzielnego otwarcia do zamknięcia środy, tylko w paśmie 0–10% nad SMA200 | US100 D1 | #65, #71, #72 | zob. dokument | w badaniu | strategie-us100-dluzej-w-rynku-wyniki.html |
| H-014 | RSI(2) < 20 nad SMA200, wyjście RSI(2) > 85 | US100 D1 | #64 | zob. dokument | w badaniu | strategie-us100-dluzej-w-rynku-wyniki.html |

### Otwarte (warte jednego przebiegu, jeszcze nie w silniku)

| ID | Hipoteza | Instrument · interwał | Dlaczego otwarta | Stan |
|---|---|---|---|---|
| H-015 | Kontynuacja dużych ruchów z 11:00–13:00 do 16:00 | US100 H1 | +8,9 bp, t 2,75 na H1 od 2017; lata 2017 i 2019 ujemne | otwarta |
| H-016 | Noc przed komunikatem FOMC (16:00 D−1 → 3:00 ET) | US100 H1 | +27 bp, t 5,0, stabilne w trzech podokresach; jedyny kierunek poza próbą względem publikacji | zablokowana · D-005 |
| H-017 | Replikacja nóg złożenia na H1 2017–23 (rada, krok C) | US100 H1 | sprawdzenie, czy nogi istniały przed 2024 | otwarta |
| H-018 | Rozmiar pozycji ∝ 1/ATR zamiast stałego depozytu (rada, krok D) | US100 | obejście szerokim stopem nie działa (stop na MINUTE od 08.2026) | zablokowana · A-002 |
| H-019 | Strategia 6 na NQ 5m od 2008 (rada, krok P) | NQ | brak serii | zablokowana · D-006 |

### Odrzucone (nie powtarzać)

| ID | Kierunek | Strategie | Dlaczego | Źródło |
|---|---|---|---|---|
| H-020 | Luki na otwarciu NY: domknięcie małej, kontynuacja dużej | #9, #10, #16 | brak przewagi | strategie-zaleznosci-miedzy-dniami.html |
| H-021 | Wczorajsze high/low jako poziomy, „sweep” płynności | #12, #17 | brak przewagi | jw. |
| H-022 | NR4/NR7 → wybicie | #27 | brak przewagi | jw. |
| H-023 | Momentum: pierwsze 30 minut gra ostatnią godzinę (Gao/Baltussen) | #7 | w 2024–26 ujemne | jw. |
| H-024 | Weekend jako pozycja; tydzień po spadkowym poniedziałku | #37, #39 | słabe w silniku | jw. |
| H-025 | BTCUSD jako filtr US100; przejścia dni tygodnia na BTC | #29 | brak przewagi | jw. |
| H-026 | Stopy i filtr SMA200 w powrocie do średniej, lustrzane shorty | — | wycinają najlepsze odbicia | jw. |
| H-027 | Powrót do średniej z-score: M5 (cała sesja, obie strony, noc) i H1 | #43, #47 | M5 −0,41 / −0,62 / −1,48, H1 −0,77 | strategie-nowe-kierunki.html |
| H-028 | Kupno dołka RSI(2) na H1 (US100, BTC) | #44, #52 | 0,00 na US100 (bessy 2018/2022), BTC ruina −2,63 | jw. |
| H-029 | Nieudane wybicie zakresu poprzedniej godziny | #48 | 5 923 transakcji, −62%/r — spread | jw. |
| H-030 | Cofnięcie RSI(3) w trendzie dnia; duża świeca M5 | #46, #50 | 0,10; −0,28 / 0,09 | jw. |
| H-031 | Donchian D1 20/10; RSI(2) D1 bez SMA200 | #54, #49 | 0,34; 0,56–0,62 przy DD 62–80% | jw. |
| H-032 | BTC long przez poniedziałek / weekend | #57 | 0,02 / 0,16 | jw. |
| H-033 | Odwrócenie końca dnia od 15:30 pod prąd ruchu od wczorajszego zamknięcia | #42 | Sharpe 0,88, ale t 0,5; rada: wyłączyć; w piątek −6 bp | rada-us100-obrady.html |
| H-034 | FOMC: pierwsza świeca M5, kierunek popołudnia / D+1 / D+2, cykl tygodni parzystych, decyzja jako sygnał, noc po decyzji | #62 | ρ ≈ 0; noc po decyzji 2017–26 −2 bp netto | strategie-fomc.html |
| H-035 | Strategia 6/#34 w dniu D+1 po FOMC; kontra z tego | — | brak przewagi, nie reguła odwrócenia | strategie-fomc.html |
| H-036 | Głęboka korekta 7%/10 dni | — | kupno na szczycie, MAE −51% | rada-us100-obrady.html |
| H-037 | Koniec słabego miesiąca (doba CFD); CPI/NFP przeciw pierwszej świecy | — | t 1,54; Bonferroni | jw. |
| H-038 | Binarne wyłączniki reżimu dla longów; dzielenie EOD na podgrupy | — | wycinają najlepsze transakcje | jw. |
| H-039 | Pora lunchu NY: oddawanie ruchu po 13:00, powrót kierunku poranka, stałe godziny zwrotu, wybicie zakresu 12–13, dryf Quantpedii, „noon swoon” | — | potwierdzona tylko niższa zmienność; lunch służy do skalowania stopów | us100-efekt-lunchu.html |
| H-040 | Średnia sesji / VWAP jako przełącznik long/short | — | koszty | us100-strategie-m5-m15-2026-12.html |
| H-041 | Donchian/Keltner M15, przecięcia EMA M5 | — | przesiew, |t| < 2,5 | jw. |
| H-042 | ORB 5 i 30 min; kierunek pierwszej świecy M5/M15 | — | przesiew | jw. |
| H-043 | Zakres Azji, pierwsza godzina Londynu, kontra po wymieceniu zakresu poranka/nocy | — | przesiew | jw. |
| H-044 | Duża świeca 8:30 jako zastępnik kalendarza; cena przy skraju zakresu o 14:00; duży dzień → ostatnia godzina | — | przesiew | jw. |
| H-045 | Okresowość dobowa, 48 półgodzin doby | — | żadna |t| > 2,5 | jw. |
| H-046 | Wybicie zakresu pierwszej godziny (K2), zakres nocny (K3) | — | K2: połowa wyniku z 8–9.04.2025; K3 zależy od kotwicy | jw. |

## Braki danych

Licznik = ile hipotez w rejestrze blokuje. Sortować malejąco w każdym artefakcie.

| ID | Brak | Blokuje | Licznik | Co by odblokowało |
|---|---|---|---|---|
| D-001 | Świece MINUTE tylko dla US100 (od 08.2026) i US500 (od 12.2026); złoto, ropa i BTC bez nich | strategie ze stopem, celem i zleceniem oczekującym na tych instrumentach | 0 | włączenie zbierania MINUTE w terminalu; historia rośnie tylko do przodu |
| D-002 | Złoto i ropa: około roku historii (295 świec D1) | strategie D1/W1 na surowcach | 0 | głębsza historia od dostawcy |
| D-003 | Wolumen (get_candles go nie zwraca) | VWAP z wolumenem, profil wolumenu, potwierdzenie wybicia | 0 | `docs/dostawcy-danych-wolumen.html` |
| D-004 | Dane opcyjne (GEX, zakres implikowany, IV) | poziomy gammy, IV jako filtr | 0 | `docs/strategie/dane-opcyjne-dostawcy-i-koszty-2026-12.html` |
| D-005 | Kalendarz makro jako seria (FOMC, CPI, NFP) | H-016 i każda reguła wokół publikacji | 1 | źródło kalendarza w archiwum; dziś dzień FOMC rozpoznaje się z zakresów świec (18/22) |
| D-006 | Serie spoza capital.com: NQ od 2008, VIX, rentowności (TY) | H-019, filtry zmienności implikowanej | 1 | zbieranie US500/TY/VIX (rada, krok I) |
| D-007 | Pomiar spreadu minutowego i godziny rolowania | wiarygodność kosztów strategii M5 | 0 | rada, krok A |
| D-008 | H1 2017–18 bez części świec 16:00–17:00 ET | wyjścia „o 16:00” na H1 wykonują się o 18:00 | 0 | na H1 wychodzić o 15:00 |

## Ograniczenia aplikacji

| ID | Ograniczenie | Blokuje | Licznik | Co by odblokowało |
|---|---|---|---|---|
| A-001 | Jedna strategia to jeden instrument | portfel, pary, rotacja | 0 | decyzja operatora z 24.10: tak zostaje; laboratorium tylko liczy, ile pomysłów na tym traci |
| A-002 | `sizing.value` nie przyjmuje formuły | H-018 | 1 | rozszerzenie języka |
| A-003 | Brak walidacji krokowej (walk-forward) | ocena stabilności parametrów | 0 | etap 3 silnika |
| A-004 | Bieg nie ma powłoki: każde sprawdzenie to liczona próba | tani przesiew wielu reguł | 0 | narzędzie przesiewu w silniku albo mniej, lepiej wybranych hipotez |
| A-005 | Brak kalendarza giełdy w języku (święta, dzień miesiąca, wygasanie opcji) | reguły kalendarzowe | 0 | mała zmiana OpenSpec (rada, krok E) |
| A-006 | Stały spread w modelu kosztów | koszty poza godzinami NY | 0 | model spreadu z D-007 |
| A-007 | Okno funkcji nie może być formułą | średnia od otwarcia sesji | 0 | obejście: `sum(x if sb > 0 else 0, 78) / sb` |

## Pułapki silnika (czytać przed pisaniem dokumentu)

- Zimą 16:00 ET = 21:00 UTC, godzina rolowania: wyjście na otwarciu świecy 21:00 UTC płaci finansowanie za noc. Wzór
  z #42 rew. 4: `mtc <= 0 or (mtc <= 5 and hour == 20)`.
- Nowa pozycja nie otwiera się na świecy, na której zamyka się poprzednia — składając nogi, wyjście poprzedniej o świecę
  wcześniej.
- 9.04.2025 (+762 bp w godzinę) sam ustawia średnie: zawsze wynik bez najlepszego dnia i bez pięciu najlepszych
  transakcji, mediana i odsetek dni zamiast samej średniej.
- Na 750 sesjach M5 widać dopiero przewagę ≥ 4 bp (70 min w pozycji) do ≥ 13 bp (reguły rzadkie, sesyjne).
- Obejścia: wczoraj o tej porze `value_when(warunek, x)[1]`; zakres od zamknięcia poprzedniej sesji
  `value_when(sb == 1, highest_since(mtc == -5, high)[1])`; `trail` to `{distance, after_r}`; `daily_stop_r` ujemne.
- BTCUSD: przerwa 21:00–21:05 UTC codziennie i sob. 05:00–07:00 UTC; cisza w tych oknach to nie dziura w danych.
- `OIL_CRUDE` M30–D1 ma w archiwum stan `unknown`: archiwum nie zna godzin handlu tego rynku i nie odróżnia weekendu od
  awarii. M5/M15 zbierają się normalnie (sprawdzone 14.12.2026, 00:16).

## Dziennik decyzji operatora

| Data | Decyzja |
|---|---|
| 24.10.2026 | Strategie jako dane; jeden instrument; tylko badania; silnik nie ocenia. |
| 31.10.2026 | Rada: najpierw rozmiar ∝ 1/ATR, kontrole, spread, kalendarz, H1; złożenia #58/#53/#55 zamrożone, nie na demo. |
| 29.11.2026 | Handel 23/5 nie zmienia strategii otwarcia NY; progi obserwacji marzec–maj 2027. |
| 12.12.2026 | K1 i K4 jako #74 i #75, każda jedna próba, bez strojenia do nowych danych. |
| 13.12.2026 | Nocne laboratorium: dwa biegi, rejestr, pytania; pilot koncepcji bez kodu od 14.12. |
