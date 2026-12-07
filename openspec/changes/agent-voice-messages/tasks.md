## 1. Workbench: transkrypcja

- [x] 1.1 `python-multipart` jako bezpośrednia zależność; ustawienie `transcribe_model` w `agent/config.py` i `AGENT_TRANSCRIBE_MODEL` w `workbench/config.py` oraz `.env.example`
- [x] 1.2 `agent/transcription.py`: wywołanie `POST /audio/transcriptions` (`file`, `model`, `languages[]` pl i en) przez `httpx`, limit czasu 120 s, mapowanie odmów na powody, klucz nigdy w treści
- [x] 1.3 Trasa `POST /transcriptions` (`TranscriptionOut{text, language}`), limit 8 MB i pusty plik przed OpenAI, transkryptor w `State` do podmiany w testach, wpis w logu z rozmiarem
- [x] 1.4 Testy: moduł transkrypcji na `httpx.MockTransport` (pola żądania, mapowanie błędów, pusty tekst), trasa z jednym przejściem i jedną odmową
- [x] 1.5 Skill `contract-sync` (terminal, pocket, iOS)

## 2. Terminal

- [x] 2.1 `jsonClient` przyjmuje `FormData` (bez nagłówka JSON); `transcribe` w `agentApi`
- [x] 2.2 Nagrywanie `MediaRecorder` z wyborem formatu, limitem 5 minut i błędami nazwanymi (brak wsparcia, odmowa, brak urządzenia)
- [x] 2.3 Mikrofon w polu wiadomości panelu: nagrywanie z czasem, „Wyślij”, „Anuluj”, „Przepisuję…”, błąd pod polem; tekst idzie istniejącym wysłaniem
- [x] 2.4 Testy: nagranie → przepisanie → wysłanie, anulowanie, odmowa zgody

## 3. iPhone

- [x] 3.1 `expo-audio` i plugin z opisem zgody na mikrofon w `app.config.ts`
- [x] 3.2 `Http` przyjmuje `FormData`; `transcribe` w `src/agent/api.ts`
- [x] 3.3 Nagrywanie z opcjami z AgenticEnglish, limit 5 minut, kasowanie pliku; mikrofon w `AgentScreen`
- [x] 3.4 Testy: przepisanie wysyła tekst, odmowa zgody, plik skasowany
- [x] 3.5 Build Release na telefon

## 4. Zamknięcie

- [x] 4.1 README pakietu `agent` i workbencha: trasa transkrypcji, ustawienie, brak przechowywania
- [x] 4.2 `review.md`
