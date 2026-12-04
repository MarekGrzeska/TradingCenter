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

export function createChannel(post: (text: string) => void): Channel {
  let isReady = false;
  let queue: ToPage[] = [];
  // Remembered across a reload of the page, which loses everything it drew.
  let theme: ToPage | null = null;
  let lastSnapshot: ToPage[] = [];

  const deliver = (message: ToPage) => post(JSON.stringify(message));

  return {
    send(message) {
      if (message.kind === "theme") theme = message;
      if (!isReady) {
        queue.push(message);
        return;
      }
      deliver(message);
    },
    snapshot(resolution, bars) {
      lastSnapshot = snapshotMessages(resolution, bars);
      if (!isReady) {
        queue = queue.filter((m) => m.kind === "theme");
        queue.push(...lastSnapshot);
        return;
      }
      for (const part of lastSnapshot) deliver(part);
    },
    ready() {
      isReady = true;
      const waiting = queue;
      queue = [];
      for (const message of waiting) deliver(message);
    },
    reset() {
      isReady = false;
      queue = [...(theme === null ? [] : [theme]), ...lastSnapshot];
    },
  };
}
