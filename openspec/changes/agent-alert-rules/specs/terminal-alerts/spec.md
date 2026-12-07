## ADDED Requirements

### Requirement: Lista pokazuje regułę agenta i wartość formuły

Wiersz reguły MUST pokazywać znaczek „od agenta”, gdy autorem utworzenia albo ostatniego zapisu jest agent. Dymek znaczka
MUST mówić, który z tych zapisów był agenta. Reguła wartości formuły MUST pokazywać w wierszu instrument, rozdzielczość
i formułę dosłownie, a obok porównanie z progiem i ostatnią odczytaną wartość z jej wiekiem. Formularz reguły MUST NOT
oferować edycji formuły: reguła z formułą MUST dać się włączyć, wyłączyć, usunąć, zmienić zdaniem i zmienić w polach
innych niż formuła. Reguła wartości rysunku (`drawing_distance`) MUST pokazywać instrument, numer rysunku, mierzone
pole z porównaniem i progiem oraz ostatnią wartość z wiekiem. Formularz MUST NOT oferować `drawing_distance` nowej
regule, bo numer rysunku daje agent, który rysunki czyta.

#### Scenario: Reguła założona przez agenta

- **WHEN** agent założył regułę „US100 przy EMA 12”
- **THEN** jej wiersz MUST mieć znaczek „od agenta” oraz pokazywać `abs(close - ema(12))`, `≤ 20` i ostatnią wartość

#### Scenario: Wartość sprzed godziny

- **WHEN** ostatnia odczytana wartość reguły ma ponad dziesięć jej interwałów
- **THEN** wiersz MUST pokazywać wiek tej wartości tak, żeby nie wyglądała na bieżącą

#### Scenario: Reguła na rysunku

- **WHEN** agent założył regułę na odległość ceny US100 od rysunku 12
- **THEN** jej wiersz MUST pokazywać `US100`, `rysunek 12`, `abs_distance ≤ 20` i ostatnią wartość
