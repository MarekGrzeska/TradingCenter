# tc-chart

The chart's drawing primitives (`RayPrimitive`, `TrendlinePrimitive`, `ZonePrimitive`, `SpanPrimitive`, `TimeProfilePrimitive`,
`MarkPrimitive`) and a drawing's caption with its note mark (`drawingCaption`),
its time-window arithmetic (`chartWindow`, `timeCoordinates`), the candle merge and the colour tokens, as TypeScript
source. Two consumers take it with `file:../../packages/tc-chart`: **`modules/terminal`** and the chart page inside
**`modules/ios`**. The first TypeScript package here; the Python ones are under `packages/tc-*` with a `pyproject.toml`.

No React and no DOM beyond what `lightweight-charts` draws on. `lightweight-charts` is a *peer* at exactly 5.0.9: the
consumer's copy is the one the primitives are attached to. Differences between consumers are parameters — the colours
arrive as CSS custom properties read by `theme.ts`, never as a branch on who is asking.

A consumer holds a *copy* made by its own `pnpm install`, not a link: after a change here, run `pnpm install` in the
terminal and in `modules/ios` before their tests, or they test the old primitives.

`pnpm install` · `pnpm test` · `pnpm typecheck`. Its tests move with the code and run in both consumers' jobs.
`openspec/changes/ios-app` D3 says why it is a package and not a copy.
