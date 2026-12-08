import { useState } from "react";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { Refused, reasonsFor, type Automation, type AutomationsApi, type InputValue } from "./automationsApi";

/** "Run now": the automation's input fields, each with its default, and the reasons the package gave beside each. */
export function RunNowDialog({
  api,
  automation,
  onStarted,
  onClose,
}: {
  api: AutomationsApi;
  automation: Automation;
  onStarted(runId: number): void;
  onClose(): void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(automation.inputs.map((f) => [f.name, f.default === null || f.default === undefined ? "" : String(f.default)])),
  );
  const [reasons, setReasons] = useState<string[]>([]);

  async function run() {
    setReasons([]);
    const input: Record<string, InputValue> = {};
    for (const field of automation.inputs) {
      const text = (values[field.name] ?? "").trim();
      if (text === "") continue;
      input[field.name] =
        field.type === "boolean" ? text === "true" : field.type === "string" ? text : Number(text);
    }
    try {
      onStarted(await api.run(automation.name, input, new AbortController().signal));
    } catch (cause) {
      if (cause instanceof Refused) setReasons(cause.reasons);
      throw cause;
    }
  }

  return (
    <ConfirmDialog
      title={`Run ${automation.name} now`}
      confirmLabel="Run"
      busyLabel="Queuing…"
      fallbackError="the run could not be queued"
      onConfirm={run}
      onClose={onClose}
    >
      <div className="space-y-3 text-sm">
        {automation.inputs.length === 0 && <p className="text-ink-muted">This automation takes no input.</p>}
        {automation.inputs.map((field) => (
          <div key={field.name} className="space-y-1">
            <label htmlFor={`run-input-${field.name}`} className="block text-xs text-ink-muted">
              {field.name}
              {field.required ? " *" : ""} {field.description && `— ${field.description}`}
            </label>
            <input
              id={`run-input-${field.name}`}
              className="w-full rounded border border-border bg-panel px-2 py-1 text-sm text-ink"
              value={values[field.name] ?? ""}
              onChange={(e) => setValues((was) => ({ ...was, [field.name]: e.target.value }))}
            />
            {reasonsFor(reasons, `input.${field.name}`).map((r) => (
              <p key={r} role="alert" className="text-xs text-critical">{r}</p>
            ))}
          </div>
        ))}
        <p className="text-xs text-ink-faint">The runner on the server picks it up within a minute.</p>
      </div>
    </ConfirmDialog>
  );
}
