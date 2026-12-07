## ADDED Requirements

### Requirement: Reguły zmienia operator i agent rozmowy, nigdy zespół

Reguły MUST być tworzone, zmieniane, włączane, wyłączane i usuwane przez kontrakt REST albo przez narzędzia zapisujące
pakietu. Narzędzia zapisujące MUST trafiać do rejestru rozmowy i na powierzchnię MCP pakietu. MUST NOT trafiać do rejestru
zespołów. Narzędzie zapisujące MAY zmienić każdą regułę, także założoną przez operatora. Zapis narzędziem MUST przechodzić
tę samą walidację i te same odmowy co zapis przez REST. Usunięcie narzędziem MUST podawać nazwę reguły i MUST zostać
odrzucone, gdy nazwa nie zgadza się z zapisaną.

Zespół działa bez operatora i czyta teksty pisane przez obcych (transkrypcje, posty), więc reguła założona po
wstrzykniętej instrukcji przeżyłaby cały przebieg. Rozmowa i Claude Code mają operatora po drugiej stronie.

#### Scenario: Agent zakłada regułę na prośbę operatora

- **WHEN** operator mówi w rozmowie „daj znać pushem, gdy EURUSD przebije 1,10”, a agent woła narzędzie tworzące regułę
- **THEN** reguła MUST zostać zapisana, MUST być włączona i MUST pojawić się na liście reguł jako założona przez agenta

#### Scenario: Agent zapisuje regułę z wadą

- **WHEN** agent woła narzędzie tworzące regułę z adresatem, którego brama nie zna
- **THEN** zapis MUST zostać odrzucony z tymi samymi powodami i polami, które dostałby formularz

#### Scenario: Zespół szuka narzędzia zapisującego regułę

- **WHEN** przeszukuje się narzędzia pakietu alertów dostępne w rejestrze zespołów
- **THEN** MUST NOT znaleźć się w nich narzędzie tworzące, zmieniające, przełączające ani usuwające regułę

#### Scenario: Usunięcie z niezgodną nazwą

- **WHEN** agent woła usunięcie reguły 7 z nazwą, która nie jest nazwą reguły 7
- **THEN** reguła MUST pozostać, a odpowiedź MUST podawać nazwę, którą reguła 7 ma naprawdę

### Requirement: Reguła mówi, kto ją założył i kto ją ostatnio zmienił

Reguła MUST nieść autora utworzenia i autora ostatniego zapisu, każdy jako `operator` albo `agent`. Każdy zapis przez REST
MUST ustawiać autora ostatniego zapisu na `operator`, a każdy zapis narzędziem na `agent`. Dotyczy to utworzenia, zmiany,
włączenia i wyłączenia. Wyłączenie reguły jednorazowej po odpaleniu MUST NOT zmieniać autora. Reguły zapisane przed tą
zmianą MUST mieć obu autorów `operator`.

#### Scenario: Operator poprawia regułę agenta

- **WHEN** operator zmienia w terminalu regułę, którą założył agent
- **THEN** reguła MUST mieć autora utworzenia `agent` i autora ostatniego zapisu `operator`

### Requirement: Zapis agenta jest zgłaszany operatorowi pushem

Po każdym udanym zapisie narzędziem (utworzeniu, zmianie, włączeniu, wyłączeniu, usunięciu) pakiet MUST wysłać push na
każde zarejestrowane urządzenie operatora. Push MUST nazywać regułę i to, co się z nią stało. Push o regule, która nadal
istnieje, MUST prowadzić do tej reguły. Zapis MUST NOT zależeć od pushu: gdy APNs nie jest skonfigurowane albo nie dostarczy,
zapis MUST zostać, a odpowiedź narzędzia MUST mówić, że operator nie został powiadomiony i dlaczego. Zapis przez REST MUST NOT
wysyłać takiego pushu.

#### Scenario: Agent zmienia próg

- **WHEN** agent zmienia próg reguły „US100 przy EMA 12” z 20 na 15 pkt
- **THEN** operator MUST dostać push z nazwą tej reguły, mówiący, że agent ją zmienił

#### Scenario: Brak APNs

- **WHEN** agent zakłada regułę, a pakiet nie ma ustawień APNs
- **THEN** reguła MUST zostać zapisana, a odpowiedź narzędzia MUST mówić, że push nie wyszedł z powodu braku APNs

## MODIFIED Requirements

### Requirement: Zapis odrzuca regułę, która nie mogłaby zadziałać

Zapis reguły MUST zostać odrzucony z powodem nazywającym wadliwe pole, gdy reguła wskazuje
narzędzie, którego katalog nie ogłasza, narzędzie zapisujące, argument spoza schematu narzędzia,
pole wyniku, które według schematu nie jest liczbą, typ zdarzenia, którego nikt nie ogłosił, atrybut
spoza schematu typu zdarzenia, porównanie niepasujące do typu atrybutu albo szablon odwołujący się do
nieznanego pola. Ta sama walidacja MUST obowiązywać przy zapisie i przy szkicu ze zdania.

Reguła wartości, która przeszła powyższe sprawdzenia, MUST zostać raz odczytana przed zapisem. Gdy narzędzie odmówi
wywołania, zapis MUST zostać odrzucony z powodem odmowy przy polu argumentów. Odczyt, który się nie udał, bo narzędzie
było niedostępne albo odpowiedź nie niosła liczby, MUST NOT blokować zapisu: rynek bywa zamknięty, a archiwum chwilowo
nieosiągalne. Odczytana wartość MUST wracać w odpowiedzi.

Literówka przyjęta przy zapisie jest regułą, która milczy zawsze. Taka reguła wygląda tak samo jak
reguła, której warunek po prostu się nie spełnił.

#### Scenario: Pole wyniku, które nie jest liczbą

- **WHEN** operator zapisuje regułę stanu porównującą pole tekstowe z liczbą
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym to pole

#### Scenario: Nieogłoszony typ zdarzenia

- **WHEN** operator zapisuje regułę zdarzenia z typem, którego żaden pakiet nie ogłosił
- **THEN** zapis MUST zostać odrzucony z powodem nazywającym ten typ

#### Scenario: Formuła, której narzędzie nie przyjmuje

- **WHEN** zapisuje się regułę czytającą wartość formuły `abs(close - emaa(12))`
- **THEN** zapis MUST zostać odrzucony z powodem narzędzia, który nazywa nieznaną nazwę `emaa`

#### Scenario: Rynek zamknięty przy zapisie

- **WHEN** zapisuje się poprawną regułę z formułą w sobotę, gdy formuła nie ma świecy w budowie
- **THEN** reguła MUST zostać zapisana, a odpowiedź MUST nieść wartość z ostatniej zamkniętej świecy albo powód, dla
  którego wartości nie było

## REMOVED Requirements

### Requirement: Reguły zmienia tylko operator

**Reason**: Operator chce, żeby agent rozmowy zakładał i zmieniał reguły sam, bez przepisywania propozycji do formularza.
Argument, że kto zmienia reguły, ten może przekierować alerty, jest słabszy, niż wyglądał: rozmowa już pisze do każdego
związanego adresata przez `send_telegram_message`, a walidacja zapisu dopuszcza wyłącznie adresatów, których powiązał
operator. Prawdziwe ryzyko, czyli reguła trwalsza niż rozmowa i założona po wstrzykniętej instrukcji, dotyczy zespołów,
więc zespoły zostają przy odczycie.
**Migration**: Zastępuje je wymaganie „Reguły zmienia operator i agent rozmowy, nigdy zespół”. Test, który sprawdzał brak
narzędzia zapisującego, sprawdza teraz rejestr zespołów.
