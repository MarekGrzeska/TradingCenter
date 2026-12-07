## ADDED Requirements

### Requirement: Głosówka w czacie na telefonie

Zakładka Agent MUST mieć w polu wiadomości przycisk mikrofonu. Pierwsze naciśnięcie MUST poprosić o zgodę na mikrofon
z opisem po polsku. Nagranie (m4a, mono) MUST pokazywać upływający czas oraz akcje „Wyślij” i „Anuluj”, zatrzymywać się
samo po 5 minutach i iść wtedy jak po „Wyślij”. Po „Wyślij” aplikacja MUST przepisać nagranie przez `POST /transcriptions`
i wysłać tekst jak wiadomość napisaną. Plik nagrania MUST zostać skasowany z telefonu po przepisaniu, po błędzie i po
„Anuluj”. Odmowa zgody i błąd przepisania MUST być widoczne pod polem, a do agenta MUST NOT trafić nic.

#### Scenario: Głosówka z telefonu

- **WHEN** operator nagrywa pytanie w zakładce Agent i naciska „Wyślij”
- **THEN** w rozmowie stoi przepisany tekst jako wiadomość operatora, agent odpowiada strumieniem, a nagranie nie zostaje
  na telefonie

#### Scenario: Zgoda odmówiona

- **WHEN** operator odmawia zgody na mikrofon
- **THEN** pod polem stoi, że zgodę włącza się w Ustawieniach, a pisanie działa dalej
