## MODIFIED Requirements

### Requirement: Artefakty są dopisywane, a usuwa je tylko operator

Zapis MUST zawsze tworzyć nowy artefakt; treść istniejącego MUST NOT być zmieniana. Usunięcie MUST być dostępne
wyłącznie operatorowi przez kontrakt REST, z aplikacji mających rolę działań operatora (terminal i aplikacja iOS).
Powierzchnia narzędziowa — także narzędzia rozmowy — MUST NOT zawierać narzędzia usuwającego ani zmieniającego
artefakt. Usunięcie biegu albo automatyzacji MUST NOT usuwać artefaktów.

#### Scenario: Ponowna analiza tego samego artykułu

- **WHEN** drugi bieg zapisuje analizę artykułu, dla którego artefakt już istnieje
- **THEN** MUST powstać drugi artefakt, a pierwszy MUST pozostać bez zmian

#### Scenario: Model szuka narzędzia usuwającego

- **WHEN** przeszukuje się powierzchnię narzędziową pakietu
- **THEN** MUST NOT znaleźć się w niej narzędzie usuwające artefakt

#### Scenario: Usunięcie z telefonu

- **WHEN** aplikacja iOS woła usunięcie artefaktu
- **THEN** artefakt MUST zostać usunięty

## ADDED Requirements

### Requirement: Listę artefaktów da się przeszukać i zawęzić

Lista artefaktów — w kontrakcie REST i w narzędziach — MUST przyjmować: słowa szukane w tytule i streszczeniu bez
względu na wielkość liter, z których każde MUST wystąpić, choć niekoniecznie obok siebie, kolekcję, nazwę automatyzacji, z której pochodzi artefakt, oraz kierunek (od najnowszego
albo od najstarszego). Stronicowanie MUST działać w obu kierunkach. Lista MUST NOT przeszukiwać treści artefaktów.

#### Scenario: Najstarsze najpierw

- **WHEN** klient prosi o artefakty automatyzacji `psv-us100` od najstarszego
- **THEN** lista MUST zaczynać się od pierwszego artefaktu tej automatyzacji, a następna strona MUST ciągnąć dalej bez
  powtórzeń

#### Scenario: Kilka słów

- **WHEN** klient szuka „PSV 8 grudnia”, a tytuł artefaktu to „PSV US100 — 8 grudnia”
- **THEN** artefakt MUST znaleźć się na liście

#### Scenario: Słowo tylko w treści

- **WHEN** szukane słowo występuje wyłącznie w treści artefaktu, a nie w tytule ani streszczeniu
- **THEN** artefakt MUST NOT znaleźć się na liście
