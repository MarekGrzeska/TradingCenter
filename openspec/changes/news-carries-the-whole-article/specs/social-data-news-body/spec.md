## Purpose

Skąd pakiet bierze pełny tekst newsa, gdy feed niesie sam lead: z oficjalnego API źródła albo ze strony
artykułu — tylko tam, gdzie źródło na to pozwala, raz na news i tak, żeby zbiór nigdy na tym nie czekał.

## ADDED Requirements

### Requirement: Każde źródło deklaruje, skąd bierze pełny tekst

Wpis źródła MUST deklarować jeden sposób zdobycia pełnego tekstu: z feedu, z oficjalnego API źródła albo
ze strony artykułu. Pakiet MUST NOT próbować sposobu, którego wpis nie deklaruje, i MUST NOT pobierać
strony artykułu źródła, którego wpis na to nie pozwala.

#### Scenario: Źródło z treścią w feedzie

- **WHEN** źródło deklaruje treść z feedu
- **THEN** pakiet MUST NOT pobierać ani API, ani strony artykułu dla jego newsów

#### Scenario: Źródło bez pozwolenia na stronę

- **WHEN** wpis źródła nie pozwala pobierać stron artykułów
- **THEN** żaden news tego źródła MUST NOT spowodować pobrania strony artykułu

### Requirement: Treść jest dopełniana raz, po zobaczeniu, i nigdy nie opóźnia zbioru

Pakiet MUST dopełniać treść w przebiegu osobnym od zbioru feedów, dla newsów już zapisanych. Porażka,
powolność ani brak odpowiedzi przy dopełnianiu MUST NOT opóźnić ani przerwać zbioru. News MUST być
dopełniany co najwyżej raz z sukcesem, a po porażce ponawiany ograniczoną liczbę razy, po czym MUST
dostać stan ostateczny, a nie czekać bez końca.

Liczba pobrań stron jednego źródła w jednym przebiegu MUST być ograniczona, a kolejne pobrania z tego
samego źródła MUST być rozłożone w czasie.

#### Scenario: Strona artykułu nie odpowiada

- **WHEN** pobranie strony artykułu kończy się błędem
- **THEN** news MUST zostać zapisany z leadem, a jego treść MUST zostać spróbowana ponownie później
- **AND** zbiór feedów w tym czasie MUST przebiegać normalnie

#### Scenario: Wyczerpane próby

- **WHEN** treści newsa nie udało się zdobyć w dozwolonej liczbie prób
- **THEN** news MUST mieć stan „nie da się” z powodem i MUST NOT być próbowany dalej

### Requirement: Strona artykułu jest pobierana tylko z hosta źródła

Pakiet MUST pobierać stronę artykułu wyłącznie z hosta zadeklarowanego we wpisie źródła, wyłącznie po
HTTPS, z ograniczeniem rozmiaru odpowiedzi i bez podążania za przekierowaniem na inny host. Adres
podany przez feed, który wskazuje gdzie indziej, MUST być odmówiony bez żądania.

Adres pochodzi z cudzego dokumentu, a pobranie go wprost pozwoliłoby feedowi kazać procesowi odpytać
dowolny adres, także wewnętrzny.

#### Scenario: Link w feedzie wskazuje obcy host

- **WHEN** feed źródła podaje link do newsa na hoście innym niż zadeklarowany
- **THEN** pakiet MUST NOT go pobierać, a news MUST dostać stan „nie da się” z powodem

#### Scenario: Przekierowanie poza źródło

- **WHEN** strona artykułu przekierowuje na inny host
- **THEN** pakiet MUST NOT podążyć za przekierowaniem

### Requirement: Pakiet przedstawia się sobą i nie obchodzi ochrony

Pobierając stronę albo API, pakiet MUST przedstawiać się własnym User-Agentem. Odpowiedź odmowna,
strona przejściowa albo wyzwanie ochrony przed automatami MUST być potraktowane jako „nie da się”, a nie
jako problem do obejścia.

#### Scenario: Strona przejściowa zamiast artykułu

- **WHEN** strona artykułu zwraca stronę przejściową bez treści artykułu
- **THEN** pakiet MUST NOT zapisać jej jako treści, a news MUST zostać z leadem

### Requirement: Przy newsie jest stan i pochodzenie treści

Każdy news MUST nieść stan treści (czeka, pobrana, nie da się, nie dotyczy) oraz pochodzenie treści,
jeśli jest (feed, API, strona). Treść zdobyta ze strony albo z API MUST być czystym tekstem z zachowanymi
akapitami, w granicy rozsądnego rozmiaru. Wyciąg, który jest krótszy niż lead albo nie jest artykułem,
MUST NOT zastąpić leadu.

#### Scenario: Treść pobrana ze strony

- **WHEN** strona artykułu zwraca artykuł w kilku akapitach
- **THEN** news MUST mieć treść z akapitami, stan „pobrana” i pochodzenie „strona”

#### Scenario: Wyciąg krótszy niż lead

- **WHEN** ekstraktor zwraca z artykułu mniej tekstu niż lead z feedu
- **THEN** treść MUST NOT zostać zapisana, a news MUST mieć stan „nie da się” z powodem

### Requirement: Brak klucza API jest stanem wspieranym

Źródło czytane przez API wymagające klucza MUST działać bez klucza: zbiór feedu przebiega normalnie,
a jego newsy mają stan „nie dotyczy” z powodem nazywającym brak klucza. Brak klucza MUST NOT blokować
startu procesu.

#### Scenario: Wdrożenie bez klucza Guardiana

- **WHEN** klucz API Guardiana nie jest ustawiony
- **THEN** newsy Guardiana MUST być zbierane z leadem i mieć stan treści mówiący, że klucza nie ma
