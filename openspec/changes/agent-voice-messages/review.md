## Verdict

Zrobione: pakiet `agent` ma trasę `POST /transcriptions`, która przepisuje nagranie modelem `gpt-transcribe` (języki `pl`
i `en`, ten sam model i parametry co w AgenticEnglish) na kluczu `AGENT_OPENAI_API_KEY` i oddaje tekst. Nie zakłada
rozmowy ani tury i nic nie zapisuje. W terminalu (panel agenta i czat strategii, bo to jeden `Composer`) i w zakładce
Agent na iPhonie jest mikrofon. Nagranie po „Send”/„Wyślij” albo po 5 minutach jest przepisywane i wysyłane jako zwykła
wiadomość operatora, a „Cancel”/„Anuluj” je wyrzuca. Na telefonie plik jest kasowany po przepisaniu, po błędzie i po
anulowaniu.

Świadomie poza zakresem (Non-Goals w `design.md`): podgląd tekstu przed wysłaniem, przechowywanie nagrań, transkrypcja w
widoku kosztów agenta. Mikrofon na telefonie zadziała dopiero po wdrożeniu workbencha z tą trasą. Do tego czasu
produkcja odpowiada 404, a aplikacja pokazuje to pod polem.

## Verified

Uruchomione 7 grudnia 2026 na gałęzi `feat/agent-voice-messages`, przed commitem:

- `modules/workbench`: `uv run pytest -q`: 3528 passed, 11 skipped. `-m db` dla `tests/agent tests/test_config*.py`:
  392 passed. `tests/agent/test_transcription.py` po dopisaniu przypadku pustego pliku: 9 passed. `uv run ruff check .`:
  All checks passed. `uv run pyright`: 0 errors, 0 warnings.
- `modules/terminal`: `vitest run`: 88 plików, 1018 passed (przed dopisaniem dwóch testów `Composer`, po nich
  `Composer.test.tsx` 5 passed). `tsc -b --noEmit` i `eslint src`: bez uwag. `node scripts/contract.mjs check`: Every
  contract is up to date.
- `modules/ios`: `jest`: 28 zestawów, 151 passed. `tsc --noEmit`: bez uwag. `node scripts/contract.mjs check`: Every
  contract is up to date. `expo prebuild -p ios`: `NSMicrophoneUsageDescription` w `Info.plist`.
- Build Release na iPhone (maare) po `expo prebuild -p ios --clean`: Build Succeeded, Installed on iPhone (maare).
- `modules/pocket`: `node scripts/contract.mjs check`: The contract is up to date. `tsc -b --noEmit`: bez uwag.
- `openspec validate agent-voice-messages --strict`: valid.

## Findings

| Severity | Where | Finding | Status |
|---|---|---|---|
| Medium | `modules/terminal/src/agent/ChatParts.tsx` `useVoiceMessage` | Zegar nagrania brał początek z efektu zależnego od `finish`, a `finish` zależało od `onSend`, które panel podaje nowe przy każdym renderze. Każde przerysowanie panelu (odczyt rysunków, aktywność) zerowało licznik, więc limit 5 minut mógł nigdy nie zadziałać | FIXED w przeglądzie: początek w `useRef` ustawianym przy starcie, `transcribe`/`onSend` w refie. Test `Composer.test.tsx` „stops the recording by itself and sends it, however often the panel re-renders” |
| Low | `openspec/.../specs/agent-chat/spec.md` | Pierwsza wersja wymagania mówiła „nagranie nie trafia na dysk”. Starlette trzyma upload powyżej 1 MB w nienazwanym pliku tymczasowym (a 5 minut m4a to ok. 2,4 MB) | FIXED w przeglądzie: wymaganie mówi „nie przeżywa żądania w żadnym pliku”, uzasadnienie w D2 |
| Info | `modules/workbench/agent/routers/transcriptions.py` | Limit 8 MB jest sprawdzany po sparsowaniu multipartu, więc większy upload zostaje odebrany w całości, zanim przyjdzie 413. Trasa jest tylko dla operatora (te same rekordy wywołujących i rola `admin`), Caddy nie ma limitu ciała | Zostaje: nikt poza operatorem nie dojdzie do trasy, a limit chroni koszt OpenAI, nie pamięć |
| Info | `modules/ios/src/agent/useVoiceMessage.ts` | Zatrzymanie nagrania bez operatora (limit albo rozmowa telefoniczna) wysyła je od razu, gdzie AgenticEnglish zostawia nagranie do decyzji | Zostaje: operator wybrał wysyłanie od razu, bez podglądu (Non-Goals) |

## Spec coverage

| Requirement / Scenario | Proven by |
|---|---|
| agent-chat · Mowa operatora staje się tekstem, a nagranie nie zostaje · Nagranie wraca jako tekst | `tests/agent/test_transcription.py::test_the_route_answers_the_text_and_keeps_nothing` (stan trasy nie ma puli bazy, więc nie ma czego zapisać) + `test_the_recording_goes_with_agenticenglish_s_model_and_both_languages` (model, `languages[]` pl i en, plik, klucz w nagłówku) |
| · Nagranie bez słów | `test_transcription.py::test_what_openai_answers_is_a_refusal_or_unavailability_and_never_the_key` (przypadek `200` z pustym tekstem: pusty tekst daje odmowę „w nagraniu nie było słów”, a trasa zamienia odmowę na 422) |
| · Za duże nagranie nie idzie do OpenAI | `test_transcription.py::test_a_recording_past_the_ceiling_or_empty_never_reaches_openai` (413 i pusty plik 422, OpenAI niewołane) |
| · OpenAI nie odpowiada | `test_transcription.py::test_no_answer_from_openai_is_unavailable`, `test_what_openai_answers_is_a_refusal_or_unavailability_and_never_the_key` (401 i 500 bez klucza w treści). Zamiana na 503 w trasie bez osobnego testu HTTP (Gaps) |
| terminal-agent-chat · Operator mówi do agenta zamiast pisać · Głosówka staje się wiadomością | `modules/terminal/src/agent/Composer.test.tsx` „is recorded, transcribed and sent as text” + `agentApi.test.ts` „uploads the recording as a file named for its format and hands back the text” |
| · Operator się rozmyśla | `Composer.test.tsx` „is thrown away on Cancel and nothing is transcribed” |
| · Brak zgody na mikrofon | `Composer.test.tsx` „says why when the browser refuses the microphone, and sends nothing” |
| · (limit 5 minut, mikrofon nieaktywny w czasie odpowiedzi) | `Composer.test.tsx` „stops the recording by itself and sends it, however often the panel re-renders”, „offers no microphone, only Stop” |
| ios-app · Głosówka w czacie na telefonie · Głosówka z telefonu | `modules/ios/src/agent/AgentScreen.test.tsx` „is transcribed, sent as the operator's text, and its file deleted from the phone” |
| · Zgoda odmówiona | `AgentScreen.test.tsx` „says where to allow the microphone when it was refused, and sends nothing” |

## Gaps

- iPhone: samoczynne zatrzymanie po 5 minutach i kasowanie pliku po błędzie przepisania i po „Anuluj” nie mają testu.
  Atrapa `expo-audio` nie odtwarza zmiany stanu nagrywarki w czasie. Logika jest ta sama co w AgenticEnglish
  (`useRecorder`), a skasowanie po udanym przepisaniu jest sprawdzone.
- Zamiana `TranscriptionUnavailable` na 503 w trasie nie ma testu HTTP. Mapowanie w module jest sprawdzone, a trasa to
  jeden `except`.
- Przejście na żywo z prawdziwym OpenAI i telefonem: krok operatora po wdrożeniu. Lokalnie nie wołano płatnego modelu.
