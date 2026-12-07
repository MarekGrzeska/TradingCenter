## MODIFIED Requirements

### Requirement: Reguła składa się ze źródła, filtra, adresata, szablonu i rytmu

Reguła MUST nieść: nazwę nadaną przez operatora, dokładnie jedno źródło (stan albo zdarzenie), filtr
właściwy temu źródłu, kanały, którymi mówi, szablon treści, czas martwy oraz tryb jednorazowy albo
powtarzalny. Kanałami są adresat bramy Telegrama i push na telefony operatora; reguła MUST mieć co najmniej
jeden z nich i MAY mieć oba. Reguła bez żadnego kanału MUST zostać odrzucona przy zapisie z powodem przy polu
adresata, a baza MUST NOT przyjąć takiego wiersza. Reguła MUST NOT nieść identyfikatora czatu.

#### Scenario: Reguła ze źródłem stanu

- **WHEN** operator zapisuje regułę „cena EURUSD powyżej 1,10” z adresatem i czasem martwym
- **THEN** reguła MUST zostać zapisana jako reguła stanu i MUST pojawić się na liście reguł jako włączona

#### Scenario: Reguła z dwoma źródłami

- **WHEN** operator zapisuje regułę, która podaje i warunek stanu, i typ zdarzenia
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym oba źródła

#### Scenario: Reguła tylko z pushem

- **WHEN** operator zapisuje regułę bez adresata Telegrama, z włączonym pushem
- **THEN** reguła MUST zostać zapisana, a lista MUST pokazywać ją bez adresata i z pushem

#### Scenario: Reguła bez kanału

- **WHEN** operator zapisuje regułę bez adresata Telegrama i z wyłączonym pushem
- **THEN** zapis MUST zostać odrzucony z powodem przy polu adresata, mówiącym, że reguła nikogo nie powiadomi

### Requirement: Reguła nazywa adresata i, gdy adresat ma kilku botów, bota

Reguła z kanałem Telegrama MUST nazywać adresata. MAY nazywać też bota, przez którego adresat ma być powiadomiony.
Reguła bez adresata MUST NOT nazywać bota. Reguła bez bota znaczy
„jedyny bot tego adresata” i MUST tak działać, dopóki adresat ma dokładnie jedno wiązanie; takie są wszystkie reguły
zapisane przed tą zmianą. Reguła bez bota dla adresata o kilku wiązaniach MUST NOT być doręczana po cichu przez któregoś
z nich: MUST być oznaczona na liście jako wadliwa z powodem nazywającym botów, a jej odpalenie MUST zakończyć się odmową
z tym powodem. Zapis MUST odrzucić regułę, która wskazuje bota, przez którego adresat nie jest związany, a także regułę
bez bota dla adresata o kilku wiązaniach — oba powody podane razem z pozostałymi.

#### Scenario: Reguła sprzed zmiany

- **WHEN** reguła zapisana bez bota wskazuje adresata, który ma jedno wiązanie
- **THEN** jej odpalenie MUST dojść przez to wiązanie, bez żadnej zmiany reguły

#### Scenario: Adresat dostaje drugiego bota

- **WHEN** adresat reguły bez bota zostaje związany także przez drugiego bota, a reguła odpala
- **THEN** odpalenie MUST zakończyć się odmową z powodem nazywającym oba boty, a reguła MUST być oznaczona jako wadliwa

#### Scenario: Reguła ze wskazanym botem

- **WHEN** adresat ma dwa wiązania, a reguła wskazuje jednego z botów
- **THEN** wiadomość MUST pójść wyłącznie przez tego bota

#### Scenario: Bot, którego adresat nie ma

- **WHEN** operator zapisuje regułę z botem, przez którego adresat nie jest związany
- **THEN** zapis MUST zostać odrzucony z powodem przy polu bota
