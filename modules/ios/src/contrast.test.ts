import { contrast } from "./contrast.ts";
import { colors, TEXT_PAIRS } from "./theme.ts";

describe("theme contrast", () => {
  it.each(TEXT_PAIRS)("%s on %s reads at 4.5:1", (foreground, background) => {
    expect(contrast(colors[foreground], colors[background])).toBeGreaterThanOrEqual(4.5);
  });
});
