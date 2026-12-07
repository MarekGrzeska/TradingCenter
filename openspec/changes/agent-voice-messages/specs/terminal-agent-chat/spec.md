## ADDED Requirements

### Requirement: Operator mówi do agenta zamiast pisać

Pole wiadomości panelu agenta MUST mieć przycisk mikrofonu, gdy przeglądarka umie nagrywać. W czasie nagrywania pole
MUST pokazywać upływający czas oraz akcje „Send” i „Cancel” (panel mówi po angielsku). „Send” MUST zatrzymać nagranie, przepisać je przez
`POST /transcriptions` i wysłać tekst tą samą ścieżką co wiadomość napisaną, więc w rozmowie stoi tekst, a nie
nagranie. „Cancel” MUST wyrzucić nagranie bez przepisywania. Nagranie MUST zatrzymać się samo po 5 minutach i pójść jak
po „Send”. Odmowa zgody na mikrofon, brak mikrofonu i błąd przepisania MUST być widoczne pod polem, a do agenta MUST
NOT trafić nic. W czasie odpowiadania agenta mikrofon MUST być nieaktywny, tak jak przycisk wysyłania.

#### Scenario: Głosówka staje się wiadomością

- **WHEN** operator naciska mikrofon, mówi i naciska „Send”
- **THEN** pole pokazuje „Transcribing…”, a po chwili w rozmowie stoi przepisany tekst jako wiadomość operatora i agent
  zaczyna odpowiadać

#### Scenario: Operator się rozmyśla

- **WHEN** operator w trakcie nagrywania naciska „Cancel”
- **THEN** nagranie znika, nic nie jest przepisywane ani wysyłane, a pole wraca do pisania

#### Scenario: Brak zgody na mikrofon

- **WHEN** przeglądarka odmawia dostępu do mikrofonu
- **THEN** pod polem stoi powód, a pisanie działa dalej
