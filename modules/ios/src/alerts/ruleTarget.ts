// A rule to open from elsewhere in the app — a push about a rule the agent wrote. Signals subscribes while it is mounted and
// takes what was asked while it was not, as the chart does with `chartTarget`. `null`: the rule is gone, show the list.
import { useEffect } from "react";

type Listener = (ruleId: number | null) => void;
let listener: Listener | null = null;
let waiting: { ruleId: number | null } | null = null;

export function openRule(ruleId: number | null): void {
  if (listener === null) waiting = { ruleId };
  else listener(ruleId);
}

export function useRuleTarget(onTarget: Listener): void {
  useEffect(() => {
    listener = onTarget;
    if (waiting !== null) {
      const { ruleId } = waiting;
      waiting = null;
      onTarget(ruleId);
    }
    return () => {
      listener = null;
    };
  }, [onTarget]);
}
