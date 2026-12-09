# ios-alarm Specification

## Purpose
Alarm na iPhonie operatora: push reguły z alarmem zamieniony w chwili odbioru w alarm AlarmKit, który gra jak budzik przy
wyciszonym telefonie i w Skupieniu, a gdy tego się nie da — głośny push jako zapas.
## Requirements
### Requirement: Push z alarmem staje się alarmem

Aplikacja na iOS 26 lub nowszym, ze zgodą operatora na alarmy, MUST w chwili odbioru pushu ze znacznikiem alarmu
zaplanować alarm AlarmKit na teraz, bez otwierania aplikacji. Alarm MUST grać dźwiękiem alarmu aplikacji w pętli także przy
telefonie wyciszonym przełącznikiem i w Skupieniu, MUST pokazywać nazwę reguły i MUST mieć przycisk „Wyłącz” oraz
„Otwórz”, który otwiera to samo miejsce co dotknięcie pushu. Jedno odpalenie MUST dać co najwyżej jeden alarm na telefonie,
także gdy push dotrze dwa razy.

#### Scenario: Przebity poziom w nocy

- **WHEN** telefon jest wyciszony i w Skupieniu „Sen”, a przychodzi push reguły z alarmem
- **THEN** telefon gra alarm marimbą na pełnym ekranie z nazwą reguły, aż operator dotknie „Wyłącz” albo „Otwórz”

#### Scenario: Ten sam push dwa razy

- **WHEN** push z alarmem tego samego odpalenia dociera drugi raz
- **THEN** na telefonie jest jeden alarm tego odpalenia, nie dwa

#### Scenario: Otwórz z alarmu

- **WHEN** operator dotyka „Otwórz” na alarmie reguły o US100
- **THEN** alarm milknie, a aplikacja otwiera wykres US100 tak jak po dotknięciu pushu

### Requirement: Bez alarmu zostaje głośny push

Gdy alarmu nie da się zaplanować — iOS starszy niż 26, brak zgody na alarmy, błąd AlarmKit albo rozszerzenie nie zdążyło —
push z alarmem MUST zostać pokazany jako powiadomienie time-sensitive z dźwiękiem alarmu aplikacji. Push z alarmem MUST
NOT być nigdy cichszy ani mniej widoczny niż zwykły push.

#### Scenario: Brak zgody na alarmy

- **WHEN** operator odmówił zgody na alarmy, a przychodzi push reguły z alarmem
- **THEN** telefon pokazuje powiadomienie z dźwiękiem marimby, przechodzące przez Skupienie, i nie gra alarmu

### Requirement: Zgoda na alarmy jest proszona przy pierwszym alarmie

Aplikacja MUST poprosić o zgodę na alarmy, gdy operator włącza alarm w formularzu reguły, a zgoda nie była jeszcze
udzielona ani odmówiona. Przy przełączniku alarmu aplikacja MUST pokazać, że alarmy są wyłączone w ustawieniach, gdy zgoda
została odmówiona, i że na tym iOS będzie tylko głośny push, gdy system jest starszy niż 26. Brak zgody MUST NOT blokować
zapisu reguły.

#### Scenario: Pierwsze włączenie alarmu

- **WHEN** operator pierwszy raz włącza alarm w regule
- **THEN** system pyta o zgodę na alarmy, a reguła zapisuje się niezależnie od odpowiedzi

### Requirement: Formularz reguły na telefonie ma przełącznik alarmu

Formularz reguły w aplikacji MUST mieć przełącznik „Alarm”, dostępny tylko przy włączonym pushu; wyłączenie pushu MUST
wyłączyć alarm. Szkic ze zdania MUST NOT zmieniać stanu przełącznika alarmu ustawionego przez operatora.

#### Scenario: Wyłączenie pushu

- **WHEN** operator wyłącza push w regule z alarmem
- **THEN** alarm wyłącza się razem z nim i reguła zapisuje się bez alarmu

