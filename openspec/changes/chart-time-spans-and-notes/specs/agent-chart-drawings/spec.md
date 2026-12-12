## MODIFIED Requirements

### Requirement: Rysunek należy do instrumentu, nie do widoku

Rysunek MUST być przypisany do instrumentu i MUST być niezależny od interwału oraz od
slotu, w którym akurat widać ten instrument. Opór jest ceną, a nie własnością pięciu minut
— ten sam rysunek MUST być widoczny na każdym wykresie tego instrumentu.

Moduł MUST znać cztery kształty rysunku:

- **poziom** — jedna cena, opcjonalnie z momentem, od którego obowiązuje;
- **strefa** — przedział między dwiema cenami, opcjonalnie z momentem początku i końca;
- **linia trendu** — dwa punkty, każdy z czasem i ceną;
- **pas czasowy** — moment początku i opcjonalnie moment końca, bez żadnej ceny. Pas
  z końcem jest oknem czasu; pas bez końca jest jedną chwilą.

Pas czasowy MUST NOT nieść ceny. Dzień decyzji banku centralnego albo godzina publikacji
danych nie są ceną, a strefa rozciągnięta od zera do ceny bez sensu, udająca pas, jest
rysunkiem, którego ceny kłamią w każdym miejscu, które je czyta.

Każdy rysunek MAY nieść etykietę i MUST nieść kolor z **palety rysunków** albo nie nieść
go wcale. Kolor spoza palety jest kolorem, którego wykres nie umie narysować.

Każdy rysunek, każdego z czterech kształtów, MAY nieść **notatkę** — tekst dłuższy niż
etykieta, mówiący, dlaczego rysunek stoi tam, gdzie stoi. Etykieta jest podpisem czytanym
na wykresie; notatka jest treścią czytaną na żądanie. Notatka MUST być tekstem w tym samym
podzbiorze Markdownu, w którym agent odpowiada w rozmowie, i MUST mieć górną granicę
długości. Notatka MUST NOT być częścią kształtu: rysunek z notatką i bez niej MUST być
rysowany w tym samym miejscu.

Paleta rysunków MUST być odrębna od palety, którą terminal koloruje wskaźniki. Rysunek jest
ustaleniem operatora, a wskaźnik odczytem z archiwum; dwie rzeczy tego rodzaju rysowane
tym samym kolorem na jednym wykresie są nierozróżnialne dokładnie wtedy, kiedy rozróżnienie
jest potrzebne. Paleta MUST nieść na tyle barw, żeby rysunki stojące obok siebie dało się
od siebie odróżnić.

Rysunek MUST być kompletny w chwili powstania: strefa bez drugiej ceny albo linia trendu
z jednym punktem nie jest rysunkiem, którego brakującą część dałoby się później dopisać.
Notatka nie jest częścią, której brak czyni rysunek niekompletnym — MAY zostać dopisana
później.

#### Scenario: Ten sam poziom na dwóch interwałach

- **WHEN** agent stawia poziom na instrumencie oglądanym w MINUTE_5, a operator przełącza na HOUR
- **THEN** poziom jest widoczny nadal, na tej samej cenie

#### Scenario: Ten sam poziom w dwóch slotach

- **WHEN** dwa sloty pokazują ten sam instrument
- **THEN** oba pokazują ten sam zestaw rysunków

#### Scenario: Strefa bez drugiej ceny

- **WHEN** agent próbuje postawić strefę podając jedną cenę
- **THEN** rysunek nie powstaje

#### Scenario: Kolor z palety rysunków

- **WHEN** agent stawia rysunek podając kolor z palety rysunków
- **THEN** rysunek powstaje w tym kolorze

#### Scenario: Kolor spoza palety rysunków

- **WHEN** agent stawia rysunek podając kolor, którego paleta rysunków nie zna
- **THEN** dostaje odmowę nazywającą ten kolor
- **AND** rysunek nie powstaje

#### Scenario: Pas czasowy dnia decyzji

- **WHEN** agent stawia pas czasowy od początku do końca dnia posiedzenia FOMC
- **THEN** rysunek powstaje bez żadnej ceny
- **AND** jest widoczny na każdym interwale tego instrumentu

#### Scenario: Pas czasowy jednej chwili

- **WHEN** agent stawia pas czasowy z samym początkiem, w chwili publikacji CPI
- **THEN** rysunek powstaje jako jedna chwila, bez końca

#### Scenario: Notatka przy poziomie

- **WHEN** agent stawia poziom z etykietą i notatką
- **THEN** rysunek niesie obie, a odczyt zwraca notatkę w całości

### Requirement: Agent stawia i kasuje rysunki narzędziem

Moduł MUST publikować modelowi narzędzie, którym stawia rysunki i kasuje istniejące,
wskazując je identyfikatorem. Tym samym narzędziem MUST dać się rysunek **zgasić
i zapalić**, wskazując go identyfikatorem tak samo jak przy kasowaniu.

Tym samym narzędziem MUST dać się **dopisać, zmienić i zdjąć notatkę** istniejącego
rysunku, wskazując go identyfikatorem. Zmiana notatki MUST NOT zmieniać niczego innego
w rysunku — ani identyfikatora, ani kształtu, ani chwili powstania. Notatka, którą da się
zmienić tylko przez skasowanie rysunku i postawienie go od nowa, zmienia identyfikator,
na który powołuje się reguła alertu.

Gaszenie i kasowanie MUST być dwiema różnymi operacjami, a nie jedną: model proszony
o schowanie linii, który ma tylko kasowanie, kasuje — i to jest dokładnie ta strata, przed
którą chroni przyrostowość poniżej.

Narzędzie MUST działać **przyrostowo**, nie deklaratywnie: niesie rysunki do dołożenia,
identyfikatory do skasowania, identyfikatory do zgaszenia i zapalenia oraz notatki do
zmiany, nigdy „komplet, który ma zostać". Odwrotnie niż polecenie wykresu
(`agent-chart-control`, „Narzędzie ustawia zawartość aktywnego slotu") — bo tam pominięcie
kosztuje jedną świecę wskaźnika, a tutaj kosztowałoby wsparcia, które operator zbierał
tygodniami, skasowane przez przeoczenie modelu.

Jedno wywołanie MUST zostać wykonane w całości albo wcale: wywołanie stawiające trzy
rysunki, z których jeden jest nie do przyjęcia, MUST NOT postawić żadnego. Ta sama reguła
MUST obejmować gaszenie, zapalanie i zmianę notatek.

Wywołanie, które każe jeden identyfikator zgasić i zapalić naraz, MUST zostać odrzucone
z nazwaniem tego identyfikatora — dwa sprzeczne polecenia o jednym rysunku nie mają
rozstrzygnięcia, które model mógłby przewidzieć. Tak samo MUST zostać odrzucone wywołanie,
które jeden identyfikator kasuje i zmienia mu notatkę.

#### Scenario: Agent stawia wsparcie i opór

- **WHEN** operator prosi o naniesienie wsparcia i oporu, a agent woła narzędzie z dwoma poziomami
- **THEN** oba pojawiają się na wykresie tego instrumentu

#### Scenario: Agent kasuje rysunek, który sam postawił

- **WHEN** agent woła narzędzie z identyfikatorem rysunku do skasowania
- **THEN** rysunek znika z wykresu

#### Scenario: Agent gasi rysunek zamiast go kasować

- **WHEN** operator prosi o schowanie poziomu, a agent woła narzędzie z jego identyfikatorem do zgaszenia
- **THEN** poziom znika z wykresu
- **AND** nadal daje się odczytać jako zgaszony

#### Scenario: Agent zapala z powrotem

- **WHEN** agent woła narzędzie z identyfikatorem zgaszonego rysunku do zapalenia
- **THEN** rysunek jest znowu na wykresie

#### Scenario: Zgaszenie i zapalenie jednego rysunku naraz

- **WHEN** agent woła narzędzie, podając ten sam identyfikator do zgaszenia i do zapalenia
- **THEN** nic się nie zmienia
- **AND** agent dostaje odmowę nazywającą ten identyfikator

#### Scenario: Wywołanie z jednym rysunkiem nie do przyjęcia

- **WHEN** agent woła narzędzie z trzema poziomami, z których jeden ma kolor spoza palety
- **THEN** nie powstaje żaden z nich
- **AND** agent dostaje odmowę nazywającą ten kolor

#### Scenario: Gaszenie identyfikatora, którego nie ma

- **WHEN** agent woła narzędzie każąc zgasić dwa rysunki, z których jeden nie istnieje na tym instrumencie
- **THEN** żaden z nich nie zostaje zgaszony
- **AND** agent dostaje odmowę nazywającą ten identyfikator

#### Scenario: Agent nie kasuje przez pominięcie

- **WHEN** agent woła narzędzie stawiające jeden poziom na instrumencie, który ma już trzy inne
- **THEN** na instrumencie są cztery poziomy

#### Scenario: Agent nie gasi przez pominięcie

- **WHEN** agent woła narzędzie gaszące jeden poziom na instrumencie, który ma już trzy inne zapalone
- **THEN** pozostałe trzy są nadal zapalone

#### Scenario: Agent dopisuje notatkę do istniejącego pasa

- **WHEN** po publikacji CPI agent woła narzędzie z identyfikatorem pasa i notatką z odczytem
- **THEN** pas niesie tę notatkę
- **AND** ma ten sam identyfikator, kształt i chwilę powstania co przedtem

#### Scenario: Agent zdejmuje notatkę

- **WHEN** agent woła narzędzie z identyfikatorem rysunku i pustą notatką
- **THEN** rysunek nie niesie już notatki i pozostaje na wykresie

#### Scenario: Skasowanie i zmiana notatki jednego rysunku naraz

- **WHEN** agent woła narzędzie, podając ten sam identyfikator do skasowania i do zmiany notatki
- **THEN** nic się nie zmienia
- **AND** agent dostaje odmowę nazywającą ten identyfikator

### Requirement: Agent odczytuje rysunki narzędziem

Moduł MUST publikować modelowi narzędzie odczytujące rysunki wskazanego instrumentu wraz
z ich identyfikatorami, kształtami, cenami albo momentami, etykietami, notatkami, chwilą
powstania oraz tym, czy są zgaszone.

Odczyt MUST mówić o zgaszonych tak samo jak o zapalonych, i MUST odróżniać jedne od
drugich. Odczyt, który je pomija, każe modelowi gasić zgaszone i nie pozwala odpowiedzieć,
co na instrumencie w ogóle stoi; odczyt, który ich nie odróżnia, każe mu opowiadać
operatorowi o liniach, których operator nie widzi.

Odczyt MUST zwracać notatkę w całości. Model, który ma dopisać do notatki odczyt danych,
MUST wiedzieć, co w niej już stoi, a skrócona notatka odesłana z powrotem skraca ją na
zawsze.

Odczyt MUST być możliwy dla instrumentu, którego terminal akurat nie pokazuje: pytanie
„co mamy naniesione na złocie" MUST NOT wymagać, żeby złoto było na ekranie.

Odczyt MUST NOT niczego zmieniać — dwa odczyty pod rząd MUST dać ten sam wynik.

Identyfikator z odczytu MUST być tym samym identyfikatorem, którym narzędzie kasujące
i gaszące wskazuje rysunek. Model, który odczytał, MUST móc skasować i zgasić bez
zgadywania.

#### Scenario: Pytanie o naniesione poziomy

- **WHEN** operator pyta, co jest naniesione na instrumencie
- **THEN** model odczytuje rysunki i wymienia je z cenami i etykietami

#### Scenario: Odczyt mówi, który rysunek jest zgaszony

- **WHEN** model odczytuje rysunki instrumentu, na którym część jest zgaszona
- **THEN** dostaje wszystkie
- **AND** widzi przy każdym, czy jest zgaszony

#### Scenario: Odczyt instrumentu spoza ekranu

- **WHEN** model odczytuje rysunki instrumentu, którego żaden slot nie pokazuje
- **THEN** dostaje je tak samo jak dla instrumentu widocznego

#### Scenario: Odczyt, potem skasowanie

- **WHEN** model odczytuje rysunki, a następnie kasuje jeden z odczytanych identyfikatorów
- **THEN** ten rysunek znika, a pozostałe zostają

#### Scenario: Odczyt, potem zgaszenie

- **WHEN** model odczytuje rysunki, a następnie gasi jeden z odczytanych identyfikatorów
- **THEN** ten rysunek jest zgaszony, a pozostałe zostają takie, jakie były

#### Scenario: Odczyt pasów i notatek

- **WHEN** model odczytuje rysunki instrumentu, na którym stoją pasy dni FOMC z notatkami
- **THEN** dostaje każdy pas z jego początkiem i końcem, bez ceny
- **AND** dostaje notatkę każdego z nich w całości

### Requirement: Odmowa rysowania nazywa, co poprawić

Narzędzie MUST odmówić rysunku, którego terminal nie mógłby narysować albo który nie
opisuje figury: instrumentu, którego archiwum nie zbiera, koloru spoza palety, strefy
o cenach równych albo odwróconych, linii trendu o dwóch punktach w tej samej chwili, ceny
niedodatniej, pasa czasowego bez początku, pasa, którego koniec nie leży po początku, pasa
niosącego cenę, notatki dłuższej niż jej granica, oraz żądania ponad sufit rysunków na
instrumencie.

Narzędzie MUST odmówić skasowania identyfikatora, którego na tym instrumencie nie ma,
zamiast milczeć — rysunek skasowany w międzyczasie ręką operatora jest informacją, której
model potrzebuje, żeby nie mówić o nim dalej. Ta sama odmowa MUST dotyczyć zmiany notatki.

Odmowa MUST wracać do modelu jako wynik wywołania wraz ze zdaniem mówiącym, co zmienić
(`agent-tools`, „Odmowa narzędzia jest wynikiem, nie awarią tury"), i MUST NOT zostawić
żadnego śladu na wykresie.

Narzędzie mierzące odległość ceny od rysunku MUST odmówić pasa czasowego ze zdaniem, że
pas nie ma ceny, od której dałoby się mierzyć — zamiast zwracać odległość, której nie ma.

#### Scenario: Instrument, którego archiwum nie zbiera

- **WHEN** model stawia rysunek na symbolu spoza zbieranych par
- **THEN** dostaje odmowę mówiącą, które symbole są zbierane
- **AND** nic nie powstaje

#### Scenario: Strefa o odwróconych cenach

- **WHEN** model stawia strefę, której górna cena jest niższa od dolnej
- **THEN** dostaje odmowę nazywającą obie ceny

#### Scenario: Linia trendu z dwoma punktami w tej samej chwili

- **WHEN** model stawia linię trendu, której oba punkty mają ten sam czas
- **THEN** dostaje odmowę mówiącą, że punkty muszą być rozsunięte w czasie

#### Scenario: Kasowanie nieistniejącego rysunku

- **WHEN** model kasuje identyfikator, którego na tym instrumencie nie ma
- **THEN** dostaje odmowę mówiącą, że takiego rysunku nie ma
- **AND** pozostałe rysunki zostają nietknięte

#### Scenario: Pas, którego koniec leży przed początkiem

- **WHEN** model stawia pas czasowy, którego koniec jest wcześniejszy niż początek albo mu równy
- **THEN** dostaje odmowę nazywającą obie chwile
- **AND** nic nie powstaje

#### Scenario: Pas z ceną

- **WHEN** model stawia pas czasowy, podając przy nim cenę
- **THEN** dostaje odmowę mówiącą, że pas nie niesie ceny

#### Scenario: Za długa notatka

- **WHEN** model stawia rysunek z notatką dłuższą niż jej granica
- **THEN** dostaje odmowę mówiącą, ile znaków wolno
- **AND** nic nie powstaje

#### Scenario: Odległość od pasa

- **WHEN** model pyta o odległość ceny od pasa czasowego
- **THEN** dostaje odmowę mówiącą, że pas nie ma ceny

### Requirement: Operator cofa rysunek ręką

Moduł MUST publikować rysunki wskazanego instrumentu, MUST pozwalać usunąć pojedynczy
rysunek i MUST pozwalać poprawić jego ceny, etykietę i notatkę, a pasa czasowego także
jego początek i koniec — bez udziału modelu i bez rozmowy.

Rysunek usunięty MUST NOT wrócić sam z siebie. Zapis agenta, którego operator nie umie
cofnąć własną ręką, jest poza tym, na co ten moduł ma pozwolenie (`agent-tools`, „Agent
zapisuje wyłącznie w widoku terminala").

Poprawienie MUST zachować tożsamość rysunku: identyfikator, którym model wskazał go przed
poprawką, MUST wskazywać go po niej. Poprawienie MUST odmówić tego samego, czego odmawia
narzędzie agenta: pasa z końcem nie po początku i notatki dłuższej niż jej granica.

#### Scenario: Operator kasuje poziom postawiony przez agenta

- **WHEN** operator usuwa poziom, który postawił agent
- **THEN** poziom znika i nie wraca po odświeżeniu strony

#### Scenario: Operator poprawia cenę poziomu

- **WHEN** operator zmienia cenę istniejącego poziomu
- **THEN** poziom rysuje się na nowej cenie
- **AND** model odczytujący rysunki widzi nową cenę pod tym samym identyfikatorem

#### Scenario: Odczyt rysunków instrumentu

- **WHEN** konsument pyta o rysunki instrumentu
- **THEN** dostaje wszystkie jego rysunki wraz z identyfikatorami
- **AND** nie dostaje rysunków innych instrumentów

#### Scenario: Operator dopisuje notatkę

- **WHEN** operator dopisuje notatkę do strefy postawionej przez agenta
- **THEN** model odczytujący rysunki widzi tę notatkę pod tym samym identyfikatorem

#### Scenario: Operator przesuwa koniec pasa

- **WHEN** operator zmienia koniec pasa czasowego na późniejszą chwilę
- **THEN** pas rysuje się do nowej chwili pod tym samym identyfikatorem
