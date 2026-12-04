// D·Tytan from the Claude Design canvas (change ios-app): one dark theme, graphite-warm with a blue accent, candles and
// profit green and red. Every colour the screens use comes from here; the chart page gets `chartVars` as CSS custom
// properties, which is how the shared chart code reads its colours (packages/tc-chart `theme.ts`).

export const colors = {
  bg: "#14120F",
  surface: "#1D1A16",
  surface2: "#27231E",
  line: "#38322B",
  text: "#F2EDE6",
  muted: "#ADA497",
  accent: "#4DA3FF",
  /** Text on the accent colour. */
  onAccent: "#14120F",
  tabBar: "#181512",
  /** Candles and profit; loss. */
  up: "#4CC38A",
  down: "#F2645A",
  warn: "#E9B44C",
} as const;

export type ColorName = keyof typeof colors;

export const radius = { card: 20, small: 12, chip: 16 } as const;
export const space = { xs: 4, s: 8, m: 12, l: 16, xl: 24 } as const;

export const type = {
  title: { fontSize: 28, fontWeight: "700", letterSpacing: -0.5 },
  heading: { fontSize: 17, fontWeight: "600" },
  body: { fontSize: 15 },
  small: { fontSize: 13 },
  kicker: { fontSize: 11, fontWeight: "700", letterSpacing: 0.9, textTransform: "uppercase" },
  number: { fontSize: 26, fontWeight: "700", letterSpacing: -0.4 },
} as const;

/** The smallest touch target, in points. */
export const MIN_TOUCH = 44;

/** What the shared chart code reads, as CSS custom properties on the chart page. */
export const chartVars: Record<string, string> = {
  "--color-panel": colors.bg,
  "--color-ink": colors.text,
  "--color-ink-muted": colors.muted,
  "--color-grid": "#262119",
  "--color-axis": colors.line,
  "--color-up": colors.up,
  "--color-down": colors.down,
  "--color-accent": colors.accent,
  "--color-indicator-2": "#E9D8A6",
  "--color-indicator-4": "#E9B44C",
  "--color-indicator-5": "#E27FB0",
  "--color-indicator-6": "#5FD0C4",
  "--color-indicator-7": "#A99BF2",
  "--color-drawing-1": "#4DA3FF",
  "--color-drawing-2": "#A99BF2",
  "--color-drawing-3": "#9DBE3B",
  "--color-drawing-4": "#E27FB0",
};

/** The text–background pairs the screens draw; the contrast test checks each one. */
export const TEXT_PAIRS: [ColorName, ColorName][] = [
  ["text", "bg"],
  ["text", "surface"],
  ["text", "surface2"],
  ["muted", "bg"],
  ["muted", "surface"],
  ["muted", "surface2"],
  ["muted", "tabBar"],
  ["accent", "bg"],
  ["accent", "surface"],
  ["accent", "surface2"],
  ["accent", "tabBar"],
  ["onAccent", "accent"],
  ["up", "bg"],
  ["up", "surface"],
  ["down", "bg"],
  ["down", "surface"],
  ["warn", "surface"],
];
