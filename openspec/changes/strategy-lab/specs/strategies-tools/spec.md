## ADDED Requirements

### Requirement: Bieg automatyzacji zapisuje strategie i uruchamia backtesty narzędziami badawczymi

Pakiet MUST publikować na powierzchni narzędzi, z której korzysta runner, trzy narzędzia badawcze:
`automation_save_strategy`, `automation_run_backtest` i `automation_label_strategy`. Każde MUST wymagać numeru biegu
automatyzacji i MUST odmówić bez żadnego zapisu, gdy bieg nie trwa albo jego profil nie wymienia tego narzędzia. Gdy
pakiet automatyzacji nie jest częścią procesu, narzędzia badawcze MUST NOT być publikowane. Narzędzia badawcze MUST NOT
trafiać do rejestru rozmowy ani do rejestru zespołów.

`automation_save_strategy` MUST zapisywać dokument z tym samym sprawdzeniem i tymi samymi odmowami co `save_strategy`,
z autorem `automation`. Nowa strategia MUST dostać pochodzenie `automation` z nazwą automatyzacji i numerem biegu oraz
etykiety podane w wywołaniu. Kolejna rewizja i zmiana etykiet MUST być przyjmowane wyłącznie dla strategii, których
pochodzeniem jest ta sama automatyzacja. `automation_label_strategy` MUST odmówić ustawienia stanu `demo` i `live`.

`automation_run_backtest` MUST kolejkować uruchomienie strategii tej samej automatyzacji ze zlecającym `automation` i
numerem biegu, z kosztami z profilu instrumentu albo od brokera, tak jak `run_backtest`. Narzędzie MUST NOT mieć
parametru kosztów ani wyłącznika kosztów. Każde uruchomienie MUST być próbą liczoną strategii. Wyniki bieg czyta
narzędziami odczytu.

Bieg MUST mieć budżet: najwyżej tyle zapisów strategii i tyle backtestów, ile wynoszą ustawienia pakietu (domyślnie 6 i
12). Wywołanie ponad budżet MUST zostać odrzucone z nazwą budżetu i jego wartością.

#### Scenario: Nowa strategia z biegu

- **WHEN** trwający bieg 57 automatyzacji `lab-backtesty` zapisuje poprawny dokument z grupą `Laboratorium` i tagiem `h-031`
- **THEN** MUST powstać strategia z rewizją 1 autora `automation`, pochodzeniem `lab-backtesty` i biegiem 57, w grupie
  `Laboratorium`, z tagiem `h-031`

#### Scenario: Rewizja cudzej strategii

- **WHEN** bieg próbuje zapisać kolejną rewizję strategii, której pochodzeniem jest operator
- **THEN** zapis MUST zostać odrzucony z tym powodem i MUST NOT powstać żadna rewizja

#### Scenario: Trzynasty backtest

- **WHEN** bieg, który zlecił już dwanaście backtestów, zleca kolejny przy budżecie 12
- **THEN** wywołanie MUST zostać odrzucone z nazwą budżetu, a uruchomienie MUST NOT trafić do kolejki

#### Scenario: Bieg już zakończony

- **WHEN** wywołanie podaje numer biegu, który się zakończył
- **THEN** narzędzie MUST odmówić i MUST NOT niczego zapisać

#### Scenario: Narzędzie poza profilem biegu

- **WHEN** trwający bieg, którego profil nie wymienia `automation_run_backtest`, woła to narzędzie
- **THEN** wywołanie MUST zostać odrzucone

#### Scenario: Stan demo z biegu

- **WHEN** bieg ustawia swojej strategii stan `demo`
- **THEN** zapis MUST zostać odrzucony, a stan MUST pozostać bez zmian

#### Scenario: Backtest zawsze z kosztami

- **WHEN** bieg zleca backtest strategii na instrumencie z profilem kosztów
- **THEN** uruchomienie MUST zostać policzone z tym profilem, a jego zapis MUST mówić, skąd są koszty
