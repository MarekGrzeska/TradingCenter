## ADDED Requirements

### Requirement: Karta mówi, czy pełny tekst jest, przyjdzie, czy go nie będzie

Rozwinięta karta newsa MUST pokazywać pełny tekst, gdy jest, i jego pochodzenie. Gdy treść czeka na
dopełnienie, karta MUST pokazać lead i powiedzieć, że pełny tekst dopiero przyjdzie. Gdy treści nie
będzie, karta MUST pokazać lead i powód. Karta MUST NOT przedstawiać leadu jako całego artykułu.

#### Scenario: Treść w drodze

- **WHEN** operator rozwija news, którego treść czeka na dopełnienie
- **THEN** karta MUST pokazać lead i informację, że pełny tekst dopiero przyjdzie

#### Scenario: Treści nie będzie

- **WHEN** operator rozwija news, którego treści nie udało się zdobyć
- **THEN** karta MUST pokazać lead, powód i odnośnik do oryginału
