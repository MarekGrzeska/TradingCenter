// An artifact to open from elsewhere in the app — a push about a finished analysis. Archives subscribes while it is mounted and
// takes what was asked while it was not, as Signals does with `ruleTarget`. `null`: open the list.
import { useEffect } from "react";

type Listener = (artifactId: number | null) => void;
let listener: Listener | null = null;
let waiting: { artifactId: number | null } | null = null;

export function openArtifact(artifactId: number | null): void {
  if (listener === null) waiting = { artifactId };
  else listener(artifactId);
}

export function useArtifactTarget(onTarget: Listener): void {
  useEffect(() => {
    listener = onTarget;
    if (waiting !== null) {
      const { artifactId } = waiting;
      waiting = null;
      onTarget(artifactId);
    }
    return () => {
      listener = null;
    };
  }, [onTarget]);
}
