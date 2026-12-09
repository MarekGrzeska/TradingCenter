// A fire to open from elsewhere in the app — a tapped push or an alarm's "Otwórz". Archives subscribes while it is mounted and
// takes what was asked while it was not, as with `artifactTarget`.
import { useEffect } from "react";

type Listener = (fireId: number) => void;
let listener: Listener | null = null;
let waiting: number | null = null;

export function openFire(fireId: number): void {
  if (listener === null) waiting = fireId;
  else listener(fireId);
}

export function useFireTarget(onTarget: Listener): void {
  useEffect(() => {
    listener = onTarget;
    if (waiting !== null) {
      const fireId = waiting;
      waiting = null;
      onTarget(fireId);
    }
    return () => {
      listener = null;
    };
  }, [onTarget]);
}
