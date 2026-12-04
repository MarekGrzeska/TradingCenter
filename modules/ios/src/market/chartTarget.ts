// A place to send the chart from elsewhere in the app — the agent's "show on chart", a push opened on an instrument. The chart
// screen subscribes while it is mounted and takes what was asked while it was not.
import { useEffect } from "react";
import type { ChartFocusRequest } from "@tradingcenter/chart";

export interface ChartTarget {
  symbol?: string | null;
  resolution?: string | null;
  focus?: ChartFocusRequest | null;
}

type Listener = (target: ChartTarget) => void;
let listener: Listener | null = null;
let waiting: ChartTarget | null = null;

export function showOnChart(target: ChartTarget): void {
  if (listener === null) waiting = target;
  else listener(target);
}

export function useChartTarget(onTarget: Listener): void {
  useEffect(() => {
    listener = onTarget;
    if (waiting !== null) {
      const target = waiting;
      waiting = null;
      onTarget(target);
    }
    return () => {
      listener = null;
    };
  }, [onTarget]);
}
