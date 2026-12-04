// The app's end of the bridge: what is said before the page says `ready` waits, and a newer snapshot makes everything
// older about the series pointless (the page replaces the series on a snapshot), so it replaces it in the queue too.
import { snapshotMessages, type ToPage } from "./bridge.ts";
import type { Bar } from "@tradingcenter/chart";

export interface Channel {
  send(message: ToPage): void;
  snapshot(resolution: string, bars: Bar[]): void;
  /** The page is up: what waited is delivered, in order. */
  ready(): void;
  /** The page went away (reloaded, killed by the system): the next `ready` starts from the last snapshot again. */
  reset(): void;
}

/** What the page forgets on a reload and so is said again, in this order, ahead of the series. */
const STICKY = ["theme", "drawings", "indicators", "select"] as const;
type Sticky = (typeof STICKY)[number];
const isSticky = (kind: ToPage["kind"]): kind is Sticky => (STICKY as readonly string[]).includes(kind);

export function createChannel(post: (text: string) => void): Channel {
  let isReady = false;
  // What waits for the page: the sticky messages (latest of each kind), the series, then everything else in order.
  let queue: ToPage[] = [];
  const sticky = new Map<Sticky, ToPage>();
  let lastSnapshot: ToPage[] = [];

  const deliver = (message: ToPage) => post(JSON.stringify(message));
  const standing = () => STICKY.flatMap((kind) => sticky.get(kind) ?? []);

  return {
    send(message) {
      if (isSticky(message.kind)) {
        sticky.set(message.kind, message);
        if (isReady) deliver(message);
        return;
      }
      if (!isReady) queue.push(message);
      else deliver(message);
    },
    snapshot(resolution, bars) {
      lastSnapshot = snapshotMessages(resolution, bars);
      // A new snapshot makes the bars and pages of the old series pointless; a focus still means something.
      queue = queue.filter((m) => m.kind === "focus");
      if (isReady) for (const part of lastSnapshot) deliver(part);
    },
    ready() {
      isReady = true;
      const waiting = queue;
      queue = [];
      for (const message of [...standing(), ...lastSnapshot, ...waiting]) deliver(message);
    },
    reset() {
      isReady = false;
      queue = [];
    },
  };
}
