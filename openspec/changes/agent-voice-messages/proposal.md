## Why

Operator chce mówić do agenta zamiast pisać, w terminalu i na telefonie, tak jak robi to w AgenticEnglish. Tu
głosówka nie jest jednak wiadomością głosową do przechowania. Liczy się wyłącznie treść: agent dostaje tekst, a nagranie
znika zaraz po przepisaniu.

## What Changes

- Pakiet `agent` publikuje trasę `POST /transcriptions`. Przyjmuje nagranie (multipart, do 5 minut i 8 MB), przepisuje je
  modelem OpenAI `gpt-transcribe` (ten sam co w AgenticEnglish, z językami `pl` i `en`) i zwraca tekst. Nagranie nie trafia
  do bazy ani na dysk, a trasa nie zakłada tury ani rozmowy.
- Terminal i iPhone dostają w polu wiadomości mikrofon. Nagranie zatrzymane przyciskiem wysyłania jest przepisywane
  i wysyłane agentowi tą samą ścieżką co wiadomość napisana. W rozmowie zostaje tekst. Anulowanie wyrzuca nagranie,
  a nagranie przerwane limitem 5 minut idzie jak zatrzymane.
- Klucz OpenAI rozmowy (`AGENT_OPENAI_API_KEY`) służy też do transkrypcji. Model można zmienić ustawieniem
  `AGENT_TRANSCRIBE_MODEL` (domyślnie `gpt-transcribe`).
- Aplikacja iOS dostaje `expo-audio` i opis zgody na mikrofon, więc potrzebny jest nowy build natywny (Release).

## Capabilities

### New Capabilities

### Modified Capabilities
- `agent-chat`: rozmowa przyjmuje mowę przepisaną na tekst (trasa transkrypcji, brak przechowywania nagrania).
- `terminal-agent-chat`: mikrofon w panelu agenta.
- `ios-app`: mikrofon w czacie na telefonie.

## Impact

- `modules/workbench/agent`: nowa trasa i moduł transkrypcji, ustawienie `transcribe_model`. W kontrakcie OpenAPI
  pakietu dochodzi `TranscriptionOut`, więc `contract-sync` dotyczy terminala, pocket i iOS.
- `modules/terminal`: nagrywanie `MediaRecorder` w panelu agenta.
- `modules/ios`: `expo-audio`, `NSMicrophoneUsageDescription`, przycisk w zakładce Agent.
- Koszt: transkrypcja liczona przez OpenAI za minutę nagrania. Nie trafia do widoku kosztów agenta (Non-Goal w
  `design.md`).
- Bez migracji i bez kroku operatora poza nowym buildem aplikacji na telefon.
