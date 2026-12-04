import type { Bar } from "@tradingcenter/chart";
import type { ToPage } from "./bridge.ts";
import { createChannel } from "./channel.ts";

const bar = (time: number): Bar => ({ time, open: 1, high: 2, low: 0.5, close: 1.5, volume: null, forming: false });
const kinds = (posted: string[]) => posted.map((text) => (JSON.parse(text) as ToPage).kind);

describe("channel", () => {
  it("holds what is said before the page is ready and delivers it in order", () => {
    const posted: string[] = [];
    const channel = createChannel((text) => posted.push(text));

    channel.send({ kind: "theme", vars: { "--color-up": "#0f0" } });
    channel.snapshot("MINUTE_5", [bar(1)]);
    channel.send({ kind: "bar", bar: bar(2) });
    expect(posted).toEqual([]);
    channel.ready();

    expect(kinds(posted)).toEqual(["theme", "snapshot", "bar"]);
  });

  it("lets a newer snapshot replace the older one and the bars that waited behind it", () => {
    const posted: string[] = [];
    const channel = createChannel((text) => posted.push(text));

    channel.snapshot("MINUTE_5", [bar(1)]);
    channel.send({ kind: "bar", bar: bar(2) });
    channel.snapshot("MINUTE_5", [bar(1), bar(2), bar(3)]);
    channel.ready();

    expect(kinds(posted)).toEqual(["snapshot"]);
    expect((JSON.parse(posted[0] ?? "") as { bars: Bar[] }).bars).toHaveLength(3);
  });

  it("sends the theme and the last snapshot again when the page is reloaded", () => {
    const posted: string[] = [];
    const channel = createChannel((text) => posted.push(text));
    channel.send({ kind: "theme", vars: {} });
    channel.ready();
    channel.snapshot("DAY", [bar(1)]);
    posted.length = 0;

    channel.reset();
    channel.ready();

    expect(kinds(posted)).toEqual(["theme", "snapshot"]);
  });
});
