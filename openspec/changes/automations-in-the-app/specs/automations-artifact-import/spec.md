## Purpose

Zapis istniejącego pliku z komputera operatora jako artefaktu — przez Claude Code przy biurku albo z wiersza poleceń —
tak, żeby treść pliku nie przechodziła przez kontekst modelu.

## ADDED Requirements

### Requirement: Plik idzie do magazynu bez modelu

MUST istnieć polecenie, które przyjmuje ścieżkę pliku `.html`, `.htm` albo `.md` i zapisuje go jako nowy artefakt
narzędziem zapisu artefaktu, z tożsamością Claude Code przy biurku (autor `agent`). Treść pliku MUST być wysyłana przez
polecenie, a MUST NOT być przepisywana przez model. Rodzaj MUST wynikać z rozszerzenia. Tytuł MUST pochodzić z
`<title>` albo pierwszego nagłówka, chyba że podano go wprost. Kolekcja MUST dać się podać, a bez niej MUST być
`import`. Polecenie MUST wypisać identyfikator i link `tradingcenter://artifacts/<id>` nowego artefaktu.

#### Scenario: Analiza z dysku

- **WHEN** operator prosi Claude Code przy biurku o zapisanie `docs/strategie/analiza-us100-psv-2026-12-07.html` jako
  artefaktu
- **THEN** artefakt MUST powstać z tytułem z `<title>` pliku, a polecenie MUST podać jego identyfikator i link

#### Scenario: Plik innego rodzaju

- **WHEN** polecenie dostaje plik `.pdf`
- **THEN** MUST odmówić przed wysłaniem czegokolwiek, nazywając dozwolone rozszerzenia

### Requirement: Czcionki z sieci są usuwane, reszta odmów zostaje

Polecenie MUST usunąć z pliku HTML elementy `<link>` i reguły `@import` wskazujące Google Fonts i MUST powiedzieć, że to
zrobiło; strona wtedy używa czcionek awaryjnych. Polecenie MUST NOT usuwać ani zmieniać niczego innego. Każdą inną
odmowę magazynu (skrypt, zasób z sieci, rozmiar) MUST wypisać z miejscem w pliku, a artefakt MUST NOT powstać.

#### Scenario: Strona z Google Fonts

- **WHEN** plik ładuje czcionki z `fonts.googleapis.com`
- **THEN** artefakt MUST powstać bez tych odnośników, a polecenie MUST wymienić usunięte elementy

#### Scenario: Strona ze skryptem

- **WHEN** plik zawiera `<script>`
- **THEN** artefakt MUST NOT powstać, a polecenie MUST wypisać odmowę z linią i kolumną
