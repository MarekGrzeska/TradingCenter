// The live candles of one instrument into the chart's channel. The socket is held only while the app is in front: on
// `background` it is closed (no connection, no ticket), on `active` a new one opens and begins with a snapshot.
import type { Resolution } from "@tradingcenter/chart";
import { useEffect, useRef, useState } from "react";
import { AppState } from "react-native";
import type { Channel } from "../chart/channel.ts";
import { CandleStream, type MarketApi } from "./candles.ts";

export type FeedState = "connecting" | "connected" | "reconnecting" | "closed";

export function useCandleFeed(api: MarketApi, symbol: string, resolution: Resolution, channel: Channel | null): { state: FeedState; error: string | null; loaded: string | null } {
  const [state, setState] = useState<FeedState>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState<string | null>(null);
  const stream = useRef<CandleStream | null>(null);

  useEffect(() => {
    if (channel === null) return;
    setError(null);
    setLoaded(null);
    const current = new CandleStream({
      urlFor: () => api.streamUrl(symbol, resolution),
      onEvent(event) {
        if (event.kind === "snapshot") {
          channel.snapshot(resolution, event.bars);
          setLoaded(`${symbol}:${resolution}`);
        }
        else if (event.kind === "bar") channel.send({ kind: "bar", bar: event.bar });
        else if (event.kind === "status") setState(event.state);
        else setError(event.message);
      },
    });
    stream.current = current;
    if (AppState.currentState === "active") current.start();
    const subscription = AppState.addEventListener("change", (next) => {
      if (next === "active") current.resume();
      else current.pause();
    });
    return () => {
      subscription.remove();
      current.pause();
      stream.current = null;
    };
  }, [api, symbol, resolution, channel]);

  return { state, error, loaded };
}
