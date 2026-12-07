## ADDED Requirements

### Requirement: Telefon pokazuje regułę agenta i wartość formuły

Lista reguł i arkusz reguły na telefonie MUST pokazywać znaczek „od agenta”, gdy autorem utworzenia albo ostatniego zapisu
jest agent. Reguła wartości formuły MUST pokazywać instrument, rozdzielczość, formułę dosłownie, porównanie z progiem
i ostatnią odczytaną wartość z jej wiekiem. Arkusz MUST NOT oferować edycji formuły, ale MUST pozwalać regułę z formułą
włączyć, wyłączyć, usunąć i zmienić zdaniem. Reguła wartości rysunku (`drawing_distance`) MUST pokazywać instrument,
numer rysunku, mierzone pole z porównaniem i progiem oraz ostatnią wartość, a nowa reguła MUST NOT dostać jej do wyboru.
Push o zapisie agenta MUST otwierać arkusz tej reguły.

#### Scenario: Push o nowej regule agenta

- **WHEN** operator dotyka pushu „Agent założył regułę US100 przy EMA 12”
- **THEN** aplikacja MUST otworzyć arkusz tej reguły ze znaczkiem „od agenta” i formułą
