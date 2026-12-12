## ADDED Requirements

### Requirement: Pas czasowy i notatka na telefonie

Wykres aplikacji MUST rysować pas czasowy tak samo jak terminal (`terminal-chart`,
„Wykres rysuje obiekty naniesione na instrument"): pas na całej wysokości panelu cen albo
pionową linię dla pasa bez końca, bez etykiety przy osi cen, widoczny co najmniej jako
linia, gdy mieści się w jednej świecy. Obiekt niosący notatkę MUST być oznaczony na
wykresie tak samo jak w terminalu.

Arkusz otwierany dotknięciem rysunku MUST pokazywać jego notatkę w całości, odczytaną
jako Markdown, i MUST pozwalać ją dopisać, zmienić i zdjąć. Dla pasa czasowego arkusz MUST
pokazywać początek i koniec zamiast cen. Zapis MUST iść przez ten sam kontrakt rysunków co
w terminalu.

Gdy pod palcem leży pas i obiekt z ceną, MUST zostać wybrany obiekt z ceną.

Rysunek w kształcie, którego aplikacja nie zna, MUST zostać pominięty bez przerywania
odczytu pozostałych.

#### Scenario: Notatka dnia FOMC na telefonie

- **WHEN** operator dotyka pasa dnia FOMC, który niesie notatkę
- **THEN** arkusz pokazuje początek i koniec pasa oraz notatkę w całości

#### Scenario: Notatka dopisana na telefonie

- **WHEN** operator dopisuje w arkuszu notatkę do poziomu i zapisuje
- **THEN** terminal pokazuje tę notatkę przy następnym odczycie rysunków

#### Scenario: Poziom wewnątrz pasa na telefonie

- **WHEN** operator dotyka poziomu, który przecina pas czasowy
- **THEN** otwiera się arkusz poziomu, nie pasa
