## ADDED Requirements

### Requirement: Operator odpowiada na pytania biegów w terminalu

Zakładka „Automations” MUST pokazywać przy każdej automatyzacji liczbę otwartych pytań oraz panel pytań: otwarte
najpierw, każde z treścią, biegiem, wiekiem i odpowiedzią domyślną. Warianty MUST być przyciskami, obok MUST stać
pole własnego tekstu i działanie „Pomiń”. Panel MUST pozwalać zapisać i usunąć wskazówkę dla automatyzacji. Pytanie z
odpowiedzią MUST pokazywać odpowiedź, a gdy została odebrana, numer biegu, który ją odebrał. Pytania wygasłe i wycofane
MUST być pokazane jako takie, bez działań. Odmowa pakietu MUST być pokazana z powodem.

#### Scenario: Odpowiedź przyciskiem

- **WHEN** operator klika wariant przy otwartym pytaniu
- **THEN** pytanie MUST pokazać wybraną odpowiedź, a licznik otwartych pytań automatyzacji MUST zmaleć o jeden

#### Scenario: Odpowiedź odebrana przez bieg

- **WHEN** panel pokazuje pytanie, którego odpowiedź odebrał bieg 42
- **THEN** przy odpowiedzi MUST stać numer biegu 42, a zmiana MUST NOT być dostępna

#### Scenario: Pytanie wygasło w otwartym panelu

- **WHEN** operator odpowiada na pytanie, które w międzyczasie wygasło
- **THEN** panel MUST pokazać powód odmowy i pytanie jako wygasłe

### Requirement: Artefakt biegu pokazuje pytania tego biegu

Gdy otwarty w zakładce „Artifacts” artefakt pochodzi z biegu, który zostawił pytania, zakładka MUST pokazać je obok
strony, poza jej treścią, z tymi samymi działaniami co panel pytań. Treść artefaktu MUST pozostać bezwładna.

#### Scenario: Poranna lektura

- **WHEN** operator otwiera artefakt biegu, który zostawił trzy pytania
- **THEN** obok strony MUST stać trzy pytania z wariantami, a odpowiedź MUST dać się zapisać bez opuszczania artefaktu

### Requirement: Formularz automatyzacji niesie limit tur

Formularz automatyzacji MUST pokazywać i pozwalać ustawić limit tur biegu, a odmowę wartości spoza zakresu MUST pokazać
przy tym polu.

#### Scenario: Limit dla długiego biegu

- **WHEN** operator ustawia limit tur 300 i zapisuje automatyzację
- **THEN** automatyzacja na liście MUST nieść limit 300
