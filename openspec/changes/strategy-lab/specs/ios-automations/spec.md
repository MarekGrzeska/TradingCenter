## ADDED Requirements

### Requirement: Pytania biegów w aplikacji

Lista automatyzacji MUST pokazywać przy każdej liczbę otwartych pytań. Szczegóły automatyzacji MUST pokazywać jej
pytania, otwarte najpierw, z odpowiedzią domyślną, wariantami jako przyciskami, polem własnego tekstu i działaniem
„Pomiń”, oraz MUST pozwalać dopisać wskazówkę. Podgląd artefaktu z biegu, który zostawił pytania, MUST dawać wejście do
pytań tego biegu. Odpowiedź, pominięcie i wskazówka MUST NOT wymagać Face ID. Gdy zapis się nie uda, aplikacja MUST to
powiedzieć z powodem i MUST zachować wpisany tekst.

#### Scenario: Z powiadomienia do odpowiedzi

- **WHEN** operator otwiera z powiadomienia artefakt biegu, który zostawił pytania, i dotyka wariantu przy pierwszym
- **THEN** odpowiedź MUST zostać zapisana bez Face ID, a pytanie MUST pokazać wybrany wariant

#### Scenario: Brak sieci

- **WHEN** operator wysyła odpowiedź z własnym tekstem, a żądanie się nie udaje
- **THEN** aplikacja MUST pokazać błąd, tekst MUST zostać w polu, a pytanie MUST dalej być pokazane jako otwarte

#### Scenario: Odpowiedź już odebrana

- **WHEN** operator otwiera pytanie, którego odpowiedź odebrał bieg
- **THEN** aplikacja MUST pokazać odpowiedź i numer biegu bez możliwości zmiany
