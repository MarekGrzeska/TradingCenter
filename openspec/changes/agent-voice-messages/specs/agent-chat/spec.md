## ADDED Requirements

### Requirement: Mowa operatora staje się tekstem, a nagranie nie zostaje

Pakiet `agent` MUST publikować trasę `POST /transcriptions`, dostępną dla tych samych wywołujących co reszta jego tras.
Trasa przyjmuje jedno nagranie jako multipart (pole `file`) i odpowiada tekstem mowy i rozpoznanym językiem. Do
przepisania MUST używać modelu OpenAI z ustawienia `AGENT_TRANSCRIBE_MODEL` (domyślnie `gpt-transcribe`) z językami `pl`
i `en` oraz klucza `AGENT_OPENAI_API_KEY`. Nagranie MUST NOT trafić do bazy ani do logu i MUST NOT przeżyć żądania w żadnym
pliku. Po odpowiedzi zostaje z niego tylko rozmiar i format w logu. Trasa MUST NOT zakładać rozmowy ani tury: tekst trafia do agenta
dopiero wtedy, gdy klient wyśle go jako zwykłą wiadomość operatora.

Trasa MUST odmawiać przed wywołaniem OpenAI pustego pliku (422) i pliku większego niż 8 MB (413). Nagranie, którego model
nie umiał odczytać, i nagranie bez słów MUST dawać 422 z powodem po polsku. Odmowa klucza i brak odpowiedzi OpenAI MUST
dawać 503. Żadna odpowiedź ani wpis w logu MUST NOT zawierać klucza.

#### Scenario: Nagranie wraca jako tekst

- **WHEN** operator wysyła na `POST /transcriptions` nagranie, w którym mówi „pokaż mi US100 na godzinowym”
- **THEN** odpowiedź ma `text` z tym zdaniem i `language` `pl`, w bazie rozmów nie przybywa żaden wiersz, a nagranie nie
  zostaje zapisane

#### Scenario: Nagranie bez słów

- **WHEN** model zwraca pusty tekst
- **THEN** trasa odpowiada 422 „w nagraniu nie było słów” i nic nie jest wysyłane agentowi

#### Scenario: Za duże nagranie nie idzie do OpenAI

- **WHEN** plik ma więcej niż 8 MB
- **THEN** trasa odpowiada 413, a OpenAI nie jest wołane

#### Scenario: OpenAI nie odpowiada

- **WHEN** wywołanie modelu przekracza limit czasu albo klucz jest odrzucony
- **THEN** trasa odpowiada 503 z powodem, bez klucza w treści
