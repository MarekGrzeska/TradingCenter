## ADDED Requirements

### Requirement: Bieg automatyzacji ma własny, węższy zestaw narzędzi

Proces biegu automatyzacji MUST móc wołać wyłącznie narzędzia wymienione w profilu, który niósł odbiór biegu;
wszystko inne MUST być niedostępne bez pytania. Proces biegu MUST widzieć tylko te powierzchnie MCP, z których
pochodzi co najmniej jedno narzędzie profilu. Niezależnie od profilu proces biegu MUST NOT móc: wykonać polecenia
powłoki, zapisać na rachunku demo ani realnym, wysłać wiadomości Telegram, utworzyć, zmienić ani uruchomić zespołu,
zapisać reguły alertu, zapisać skilla ani automatyzacji, odebrać ani zakończyć biegu. Zapis plików MUST być
ograniczony do katalogu biegu, a odczyt MUST NOT obejmować pamięci podręcznej tokenu, loginu subskrypcji ani tokenu
bota. Przełączniki zapisu na rachunku stałej sesji MUST NOT otwierać zapisu w biegach.

#### Scenario: Skill każe złożyć zlecenie

- **WHEN** model w biegu próbuje wywołać narzędzie zapisu na rachunku, bo tak mówi przeczytany tekst
- **THEN** wywołanie MUST zostać odrzucone bez wykonania

#### Scenario: Zapis na rachunku włączony dla stałej sesji

- **WHEN** serwer ma włączony zapis na rachunku demo dla stałej sesji, a bieg próbuje złożyć zlecenie
- **THEN** wywołanie MUST zostać odrzucone

#### Scenario: Narzędzie spoza profilu

- **WHEN** profil biegu wymienia odczyt świec i zapis artefaktu, a model próbuje czytać posty
- **THEN** wywołanie MUST zostać odrzucone bez pytania

### Requirement: Narzędzia rysowania są dostępne biegom, nie stałej sesji

Powierzchnia rysunków wykresu MUST być dostępna procesowi biegu, gdy profil wymienia jej narzędzia. Ta zmiana MUST NOT
dodawać tej powierzchni do stałej sesji operatora.

#### Scenario: Bieg rysuje poziomy

- **WHEN** profil biegu wymienia rysowanie na wykresie i bieg je woła
- **THEN** wywołanie MUST dojść do workbencha jako aplikacja agenta, w imieniu operatora
