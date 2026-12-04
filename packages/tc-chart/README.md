# tc-chart

The chart's drawing primitives (`RayPrimitive`, `TrendlinePrimitive`, `ZonePrimitive`, `TimeProfilePrimitive`, `MarkPrimitive`),
its time-window arithmetic (`chartWindow`, `timeCoordinates`), the candle merge and the colour tokens, as TypeScript
source. Two consumers take it with `file:../../packages/tc-chart`: **`modules/terminal`** and the chart page inside
**`modules/ios`**. The first TypeScript package here; the Python ones are under `packages/tc-*` with a `pyproject.toml`.

No React and no DOM beyond what `lightweight-charts` draws on. `lightweight-charts` is a *peer* at exactly 5.0.9: the
consumer's copy is the one the primitives are attached to. Differences between consumers are parameters — the colours
arrive as CSS custom properties read by `theme.ts`, never as a branch on who is asking.

`pnpm install` · `pnpm test` · `pnpm typecheck`. Its tests move with the code and run in both consumers' jobs.
`openspec/changes/ios-app` D3 says why it is a package and not a copy.
