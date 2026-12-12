## MODIFIED Requirements

### Requirement: Operator wskazuje obiekt na wykresie

Terminal MUST pozwalać wskazać naniesiony obiekt kliknięciem w niego na wykresie —
wszystkie cztery kształty, nie tylko poziom. Wykres jest miejscem, w którym operator na
obiekt patrzy, więc MUST być też miejscem, w którym może go dotknąć; lista w nagłówku
MUST NOT być jedyną drogą (`terminal-chart`, „Operator zarządza naniesionymi obiektami
z listy" pozostaje w mocy jako droga druga, nie jedyna).

Trafienie MUST mieć tolerancję: linia ma grubość kilku pikseli, a wskaźnik myszy nie jest
precyzyjny co do piksela, więc kliknięcie tuż obok linii MUST liczyć się jako kliknięcie
w nią. Pas czasowy z końcem trafia się w całej jego powierzchni; pas bez końca — jak
linię, z tą samą tolerancją.

Najechanie na obiekt MUST być widoczne, zanim padnie kliknięcie — obiekt, w który można
kliknąć, i obiekt, w który nie można, MUST NOT wyglądać tak samo pod kursorem. Miejsce
wykresu bez żadnego obiektu MUST NOT udawać, że coś tam jest.

Gdy dwa obiekty nachodzą na siebie w klikniętym punkcie, wskazany MUST zostać dokładnie
jeden — kliknięcie jest wyborem, a nie zaznaczeniem wszystkiego, co leży pod kursorem.
Gdy pod kursorem leży pas czasowy i obiekt z ceną, wskazany MUST zostać obiekt z ceną. Pas
zajmuje całą wysokość wykresu, więc pas, który wygrywa, czyniłby każdy poziom w swoim oknie
nie do wskazania.

#### Scenario: Kliknięcie w poziom

- **WHEN** operator klika w narysowany poziom
- **THEN** ten poziom zostaje wskazany

#### Scenario: Kliknięcie obok linii, w granicach tolerancji

- **WHEN** operator klika kilka pikseli od linii obiektu
- **THEN** obiekt zostaje wskazany tak samo, jakby trafił dokładnie

#### Scenario: Najechanie na obiekt

- **WHEN** wskaźnik myszy znajdzie się nad obiektem
- **THEN** widać, że da się w niego kliknąć, zanim operator kliknie

#### Scenario: Kliknięcie w puste miejsce

- **WHEN** operator klika tam, gdzie nie ma żadnego obiektu
- **THEN** nic nie zostaje wskazane, a to co było wskazane przestaje być

#### Scenario: Kliknięcie w linię trendu i w strefę

- **WHEN** operator klika w linię trendu albo w strefę
- **THEN** zostaje wskazana tak samo jak poziom

#### Scenario: Kliknięcie w pas czasowy

- **WHEN** operator klika w pas czasowy tam, gdzie nie leży żaden obiekt z ceną
- **THEN** zostaje wskazany pas

#### Scenario: Poziom wewnątrz pasa

- **WHEN** operator klika w poziom, który przecina pas czasowy
- **THEN** zostaje wskazany poziom, nie pas

### Requirement: Wskazany obiekt mówi, czym jest

Wskazanie obiektu **bez notatki** MUST pokazać jego opis **przy nim**, a nie w miejscu,
którego operator musiałby szukać: kształt, ceny albo — dla pasa czasowego — początek
i koniec, etykietę oraz chwilę powstania. To jest odpowiedź na pytanie „co to za linia",
które dziś wymaga otwarcia listy i odnalezienia obiektu po cenie. Opis MUST oferować
dopisanie notatki.

Wskazanie obiektu **z notatką** MUST otworzyć **modalny dialog** z tym samym opisem i z
notatką odczytaną w całości jako Markdown. Notatka jest tekstem do przeczytania, a nie
podpisem, i MUST dostać miejsce, w którym czyta się ją jak tekst, a nie jak dymek przy
kresce. Dialog MUST pochodzić z tego samego miejsca co pozostałe dialogi terminala
(`terminal-dialogs`). Dialog MUST pozwalać zmienić i zdjąć notatkę.

Opis i dialog MUST pozwalać poprawić, zgasić i usunąć obiekt bez przechodzenia do listy,
i MUST to robić z tym samym skutkiem, co lista: skutek widoczny na wykresie od razu,
nieudana operacja powiedziana wprost, a lista i wykres zostawione takie, jakie były
(`terminal-chart`, „Operator zarządza naniesionymi obiektami z listy").

Zamknięcie dialogu — klawiszem `Escape`, przyciskiem zamknięcia albo kliknięciem poza nim —
MUST zdjąć wskazanie, tak samo jak zamknięcie opisu.

Zgaszenie MUST być odróżnialne od usunięcia w samym opisie — dwie operacje, z których
jedna jest odwracalna, a druga nie, MUST NOT wyglądać na jedną.

Zgaszenie wskazanego obiektu MUST zostawić jego opis otwarty, a opis MUST od razu
oferować zapalenie go z powrotem. Gaszenie jest odwracalne i najbliższa droga powrotna
MUST być tam, gdzie padło — opis znikający razem z obiektem odsyłałby operatora do listy
po cofnięcie tego, co właśnie zrobił jednym kliknięciem. To samo MUST dotyczyć dialogu.

Usunięcie wskazanego obiektu MUST zdjąć wskazanie razem z nim: obiektu, którego nie ma,
nie da się wskazać. To jest ta różnica między usunięciem a zgaszeniem, która MUST być
widoczna także w tym, co zostaje na ekranie.

#### Scenario: Opis wskazanego obiektu

- **WHEN** operator wskazuje poziom z etykietą
- **THEN** widzi jego kształt, cenę, etykietę i chwilę powstania obok niego

#### Scenario: Poprawienie z opisu

- **WHEN** operator zmienia cenę wskazanego obiektu w jego opisie
- **THEN** obiekt rysuje się na nowej cenie
- **AND** lista obiektów pokazuje tę samą nową cenę

#### Scenario: Zgaszenie z opisu

- **WHEN** operator gasi wskazany obiekt w jego opisie
- **THEN** obiekt znika z wykresu
- **AND** jego opis jest nadal otwarty i oferuje zapalenie go z powrotem
- **AND** obiekt jest nadal na liście, oznaczony jako zgaszony

#### Scenario: Zapalenie z opisu tuż po zgaszeniu

- **WHEN** operator gasi wskazany obiekt, a potem zapala go z tego samego opisu
- **THEN** obiekt jest znowu narysowany

#### Scenario: Usunięcie z opisu

- **WHEN** operator usuwa wskazany obiekt z jego opisu
- **THEN** obiekt znika z wykresu i z listy
- **AND** nic nie jest wskazane

#### Scenario: Nieudane poprawienie z opisu

- **WHEN** poprawienie wskazanego obiektu kończy się błędem
- **THEN** terminal mówi, że się nie powiodło
- **AND** obiekt zostaje taki, jaki był

#### Scenario: Nieudane zgaszenie z opisu

- **WHEN** zgaszenie wskazanego obiektu kończy się błędem
- **THEN** terminal mówi, że się nie powiodło
- **AND** obiekt jest nadal narysowany i nadal wskazany

#### Scenario: Wskazany obiekt zgaszony skądinąd

- **WHEN** wskazany obiekt zostaje zgaszony z listy albo przez agenta
- **THEN** znika z wykresu
- **AND** jego opis jest nadal otwarty i oferuje zapalenie go z powrotem

#### Scenario: Kliknięcie w pas z notatką

- **WHEN** operator klika w pas czasowy dnia CPI, który niesie notatkę z odczytem
- **THEN** otwiera się dialog z początkiem i końcem pasa, etykietą, chwilą powstania i notatką w całości

#### Scenario: Dopisanie notatki z opisu

- **WHEN** operator dopisuje notatkę w opisie obiektu, który jej nie miał
- **THEN** obiekt jest oznaczony na wykresie jako niosący notatkę
- **AND** następne wskazanie go otwiera dialog

#### Scenario: Zdjęcie notatki w dialogu

- **WHEN** operator zdejmuje notatkę w dialogu
- **THEN** obiekt nie niesie już notatki i jego następne wskazanie pokazuje opis przy nim

#### Scenario: Zamknięcie dialogu

- **WHEN** operator naciska `Escape` przy otwartym dialogu obiektu
- **THEN** dialog się zamyka i nic nie jest wskazane

#### Scenario: Nieudany zapis notatki

- **WHEN** zapis notatki w dialogu kończy się błędem
- **THEN** dialog mówi, że się nie powiodło, i zostaje otwarty z wpisanym tekstem
- **AND** obiekt niesie notatkę taką, jaka była
