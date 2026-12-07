## Context

AgenticEnglish przyjmuje głosówki w czacie webowym i mobilnym: nagranie (`MediaRecorder` w przeglądarce, `expo-audio`
na iOS, AAC/m4a mono 22 050 Hz 64 kb/s) idzie na serwer, który woła `POST /v1/audio/transcriptions` z modelem
`gpt-transcribe` i `languages[] = en, pl`, z limitem 5 minut. Tam nagranie jest przechowywane jako wiadomość głosowa.
W TradingCenter czat agenta to `POST /sessions/{id}/messages` (SSE), a pierwsza wiadomość zakłada rozmowę po stronie
klienta.

## Goals / Non-Goals

**Goals:**
- Mowa zamiast pisania w panelu agenta terminala i w zakładce Agent na telefonie, jednym dotknięciem.
- Ten sam model i te same parametry transkrypcji co w AgenticEnglish.
- Nagranie żyje tylko w pamięci, w czasie przepisywania.

**Non-Goals:**
- Przechowywanie i odtwarzanie nagrań, znacznik „głosówka” w transkrypcie.
- Podgląd i poprawianie tekstu przed wysłaniem. Operator wybrał wysyłanie od razu.
- Transkrypcja w widoku kosztów agenta. `usage` liczy tokeny modeli czatu; minuta transkrypcji to inna jednostka i inna
  tabela cen. Wpis w logu niesie długość nagrania.
- Głosówki w zespołach, w Telegramie i w pocket.

## Decisions

**D1. Osobna trasa `POST /transcriptions`, a nie nagranie w trasie wiadomości.** Klient przepisuje, a potem wysyła tekst
istniejącą ścieżką. Tura, strumień, zakładanie rozmowy, zatrzymywanie i ponowne wysłanie zostają bez zmian, a trasa
transkrypcji nie potrzebuje bazy.
- Rozważone: multipart w `POST /sessions/{id}/messages`. Rozmowa musiałaby istnieć przed nagraniem, a trasa SSE dostałaby
  drugi format ciała. Odrzucone.

**D2. `httpx` wprost, multipart jak w AgenticEnglish** (`file`, `model`, `languages[]`), z limitem czasu 120 s. SDK
`openai` nie musi znać parametru `languages` modelu `gpt-transcribe`. Odpowiedź: `text`, pierwszy język z `languages`.
Odmowy: brak pliku albo pusty plik i nagranie dłuższe niż 8 MB dają 422/413 przed OpenAI. 400/415/422 od OpenAI daje
422 „nie dało się odczytać nagrania”, 401/403 i brak odpowiedzi dają 503, a pusty tekst daje 422 „w nagraniu nie było
słów”. Treść błędu OpenAI trafia do logu skrócona i nigdy nie niesie klucza. Starlette trzyma upload powyżej 1 MB
w nienazwanym pliku tymczasowym, zamykanym razem z żądaniem. Dlatego wymaganie mówi „nie przeżywa żądania”, a nie
„nigdy nie dotyka dysku”.

**D3. Terminal: `MediaRecorder`, pierwszy format, który przeglądarka nagra** (`audio/webm;codecs=opus`,
`audio/ogg;codecs=opus`, `audio/mp4`). Stan nagrywania zastępuje pole tekstowe: licznik czasu, „Send” i „Cancel” (panel jest po angielsku).
Po 5 minutach nagranie zatrzymuje się i idzie jak po „Send”. W czasie przepisywania pole pokazuje „Transcribing…”,
a błąd zostaje pod polem i nic nie jest wysyłane.

**D4. iPhone: `expo-audio` z opcjami nagrania z AgenticEnglish** (m4a/AAC, mono, 22 050 Hz, 64 kb/s, czyli ok. 2,4 MB za
5 minut). Plik idzie jako `FormData` (`{uri, name, type}`) i jest kasowany po przepisaniu albo odrzuceniu. Przy pustym polu
mikrofon stoi w miejscu „Wyślij”, a po wpisaniu tekstu ustępuje przyciskowi wysyłania. Przerwanie przez system (np.
rozmowa telefoniczna) też wysyła nagranie, jak limit. Zgoda na
mikrofon po polsku w `app.config.ts`.

**D5. Ustawienie `AGENT_TRANSCRIBE_MODEL`, domyślnie `gpt-transcribe`.** Jeden klucz `AGENT_OPENAI_API_KEY` dla czatu
i transkrypcji, bo obie usługi są tej samej rozmowy.

## Risks / Trade-offs

- [Przepisanie się myli i agent dostaje zły tekst] → tekst stoi w transkrypcie jako wiadomość operatora, więc pomyłkę
  widać, a operator może ją poprawić kolejną wiadomością. Podglądu przed wysłaniem operator nie chciał.
- [Koszt bez sufitu] → limit 5 minut i 8 MB na nagranie, trasa tylko dla operatora (te same rekordy wywołujących co reszta
  `agent`).

## Migration Plan

Bez migracji. Workbench wdraża się sam po scaleniu. Aplikacja na telefon wymaga nowego buildu Release z `expo-audio`.
