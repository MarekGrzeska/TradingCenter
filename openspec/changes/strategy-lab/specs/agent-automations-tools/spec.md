## ADDED Requirements

### Requirement: Rozmowa czyta pytania biegów i odpowiada w imieniu operatora

Rozmowa MUST dostać narzędzia: odczyt pytań (z filtrem automatyzacji i stanu), odpowiedź na pytanie albo jego
pominięcie oraz zapis wskazówki dla automatyzacji. Opisy narzędzi MUST mówić, że odpowiedź i wskazówkę zapisuje się
tylko wtedy, gdy operator powiedział to wprost, i że agent mówi potem, co zapisał. Agent MUST NOT odpowiadać na
pytanie z własnej inicjatywy. Odmowy pakietu (pytanie wygasłe, odpowiedź już odebrana) MUST wracać do modelu z powodem.
Zespoły MUST NOT dostać tych narzędzi.

#### Scenario: Operator odpowiada zdaniem

- **WHEN** operator pisze w rozmowie „na pytanie 12 odpowiedz: tylko złoto”
- **THEN** agent MUST zapisać tę odpowiedź przy pytaniu 12 jako daną z rozmowy i powiedzieć, co zapisał

#### Scenario: Operator pyta, co czeka

- **WHEN** operator pyta, na co laboratorium czeka
- **THEN** agent MUST wymienić otwarte pytania z ich odpowiedziami domyślnymi i MUST NOT na żadne odpowiedzieć

#### Scenario: Odpowiedź już odebrana

- **WHEN** operator prosi o zmianę odpowiedzi, którą odebrał bieg 42
- **THEN** agent MUST przekazać odmowę z numerem biegu
