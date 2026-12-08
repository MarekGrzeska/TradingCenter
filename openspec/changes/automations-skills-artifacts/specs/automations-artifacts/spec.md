## ADDED Requirements

### Requirement: Artefakt jest dokumentem zapisanym w bazie, z opisem obok treści

Artefakt MUST nieść: tytuł, rodzaj (`html` albo `markdown`), kolekcję (krótką nazwę grupującą, np. nazwę skilla),
streszczenie, czas utworzenia, autora (`run`, `agent` albo `operator`), bieg, z którego pochodzi (gdy pochodzi z
biegu), oraz opcjonalnie adres źródła i instrument. Treść MUST być przechowywana w bazie pakietu. Lista artefaktów
MUST być odczytywana bez czytania treści i MUST nieść rozmiar treści.

#### Scenario: Artefakt z biegu

- **WHEN** bieg zapisuje stronę analizy
- **THEN** artefakt MUST być powiązany z tym biegiem, mieć autora `run` i MUST pojawić się na początku listy

#### Scenario: Lista stu artefaktów

- **WHEN** klient prosi o listę
- **THEN** odpowiedź MUST nieść opisy i rozmiary, a MUST NOT nieść treści żadnego artefaktu

### Requirement: Artefakt pamięta rysunki, które jego bieg zostawił na wykresie

Artefakt MAY nieść listę rysunków wykresu, które powstały razem z nim: instrument i identyfikatory rysunków. Lista
MUST być zwracana w opisie artefaktu, na liście i w odczycie, bez czytania treści. Odczyt listy artefaktów MUST dać się
zawęzić do kolekcji i ograniczyć do najnowszego, tak żeby kolejny bieg tej samej automatyzacji mógł usunąć z wykresu
dokładnie rysunki poprzedniego, a żadnych innych.

#### Scenario: Następna analiza sprząta po poprzedniej

- **WHEN** bieg czyta najnowszy artefakt kolekcji `psv-us100`, który niesie rysunki US100 o identyfikatorach 124–138
- **THEN** odpowiedź MUST nieść ten instrument i te identyfikatory, a MUST NOT nieść identyfikatorów rysunków
  narysowanych przez operatora

### Requirement: Artefakty są dopisywane, a usuwa je tylko operator

Zapis MUST zawsze tworzyć nowy artefakt; treść istniejącego MUST NOT być zmieniana. Usunięcie MUST być dostępne
wyłącznie operatorowi przez kontrakt REST. Powierzchnia narzędziowa MUST NOT zawierać narzędzia usuwającego ani
zmieniającego artefakt. Usunięcie biegu albo automatyzacji MUST NOT usuwać artefaktów.

#### Scenario: Ponowna analiza tego samego artykułu

- **WHEN** drugi bieg zapisuje analizę artykułu, dla którego artefakt już istnieje
- **THEN** MUST powstać drugi artefakt, a pierwszy MUST pozostać bez zmian

#### Scenario: Model szuka narzędzia usuwającego

- **WHEN** przeszukuje się powierzchnię narzędziową pakietu
- **THEN** MUST NOT znaleźć się w niej narzędzie usuwające artefakt

### Requirement: Artefakt jest samowystarczalny i bez wykonywalnej treści

Zapis artefaktu `html` MUST zostać odrzucony, gdy treść zawiera skrypt, atrybut obsługi zdarzenia, adres
`javascript:`, ramkę, formularz albo jakikolwiek zasób ładowany z sieci (obraz, arkusz stylów, czcionkę, `@import`,
`url()` z adresem sieciowym). Odmowa MUST wymienić każdy powód z miejscem. Odnośniki do otwarcia przez czytelnika
(`<a href>` z adresem `http` albo `https`) MUST być dozwolone. Treść MUST NOT przekraczać 2 MB.

#### Scenario: Obraz z adresem w sieci

- **WHEN** zapis niesie `<img src="https://example.com/a.png">`
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym zasób z sieci

#### Scenario: Rysunek SVG w treści i odnośnik do źródła

- **WHEN** treść zawiera SVG osadzone w dokumencie i odnośnik do artykułu źródłowego
- **THEN** zapis MUST zostać przyjęty

#### Scenario: Treść ponad limit

- **WHEN** treść ma 2,5 MB
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym limit

### Requirement: Magazyn składa stronę ze stylu, ciała i rysunków

Zapis artefaktu `html` MAY podać samo ciało dokumentu, nazwę stylu i listę rysunków. Magazyn MUST wtedy złożyć pełny
dokument: wstawić wskazany styl, wyrenderować każdy rysunek do SVG ze świec archiwum (instrument, rozdzielczość,
zakres czasu, poziomy i strefy z podpisami) i podstawić go w miejscu znacznika o jego identyfikatorze. Nieznany styl,
znacznik bez rysunku, rysunek bez znacznika albo instrument, którego archiwum nie śledzi, MUST odrzucić zapis z
powodem. Poziom poza zakresem cen rysunku MUST zostać pominięty i wymieniony w odpowiedzi. Rysunek MUST być taki sam
dla tych samych świec i tych samych poziomów.

#### Scenario: Ciało z dwoma rysunkami

- **WHEN** zapis niesie ciało ze znacznikami `@@FIG1@@` i `@@FIG2@@`, styl `house` i dwa opisy rysunków
- **THEN** zapisana treść MUST być pełnym dokumentem ze stylem i dwoma osadzonymi SVG w miejscach znaczników

#### Scenario: Znacznik bez opisu rysunku

- **WHEN** ciało zawiera `@@FIG3@@`, a lista rysunków go nie opisuje
- **THEN** zapis MUST zostać odrzucony z nazwą tego znacznika

#### Scenario: Archiwum świec nieosiągalne

- **WHEN** rysunek wymaga świec, a źródło świec nie odpowiada
- **THEN** zapis MUST zostać odrzucony z powodem odróżniającym brak odpowiedzi od braku danych

### Requirement: Artefakt zapisuje bieg albo agent operatora

Zapis z biegu MUST nieść identyfikator biegu w stanie `running` i MUST być przyjmowany wyłącznie od aplikacji
runnera. Zapis bez biegu MUST być przyjmowany od aplikacji z listy piszących pakietu i dostawać autora `agent`. Bieg
MUST NOT zapisać więcej artefaktów, niż wynosi sufit na bieg.

#### Scenario: Zapis na bieg zakończony

- **WHEN** zapis niesie identyfikator biegu w stanie `completed`
- **THEN** zapis MUST zostać odrzucony

#### Scenario: Claude Code przy biurku zapisuje artykuł

- **WHEN** aplikacja operatora przy biurku zapisuje artefakt bez biegu
- **THEN** artefakt MUST powstać z autorem `agent` i bez powiązania z biegiem
