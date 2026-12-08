## ADDED Requirements

### Requirement: Pakiet automatyzacji jest obecny z konfiguracji albo nieobecny

Proces MUST montować pakiet automatyzacji wtedy i tylko wtedy, gdy jego baza jest skonfigurowana. Brak konfiguracji
bazy MUST być działającą konfiguracją: proces MUST wystartować bez tego pakietu, jego ścieżki MUST NOT odpowiadać,
jego narzędzia MUST NOT być widoczne, reguły alertów z automatyzacją MUST zapisywać odmowę uruchomienia z powodem
nieobecności pakietu i mówić swoimi pozostałymi kanałami, a log startu MUST to nazwać.

Gdy baza jest skonfigurowana, pakiet podlega regule „wszystko albo nic”: jego baza nieosiągalna albo migracja nieudana
MUST zatrzymać start całego procesu. Pakiet MUST NOT importować żadnego innego pakietu: źródło świec, klient pakietu
alertów i klient dla pakietu alertów MUST być podawane przez montaż.

#### Scenario: Baza automatyzacji nieskonfigurowana

- **WHEN** proces startuje bez ustawienia bazy automatyzacji
- **THEN** proces MUST wystartować i serwować pozostałe pakiety
- **AND** odpalenie reguły z automatyzacją MUST zapisać odmowę uruchomienia z powodem nieobecności pakietu

#### Scenario: Baza skonfigurowana, ale nieosiągalna

- **WHEN** baza automatyzacji jest ustawiona, a nie odpowiada albo jej migracja się nie udaje
- **THEN** proces MUST NOT zacząć serwować czegokolwiek
- **AND** komunikat MUST nazywać bazę automatyzacji

#### Scenario: Pakiet alertów nieobecny przy obecnym pakiecie automatyzacji

- **WHEN** baza automatyzacji jest skonfigurowana, a baza alertów nie
- **THEN** automatyzacje MUST dać się uruchamiać ręcznie i z harmonogramu, a końce biegów MUST NOT być publikowane
