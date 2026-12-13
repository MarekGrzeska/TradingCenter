import { Fragment, useMemo, useState } from "react";
import { Link } from "react-router";
import { resolveEndpoints } from "../data/config";
import { workbenchIdentity } from "../data/marketData";
import { useRead } from "../data/query";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { formatInstant } from "../ui/formatTime";
import { UnreachableNotice } from "../ui/UnreachableNotice";
import { AutomationForm } from "./AutomationForm";
import { QuestionsPanel } from "./QuestionsPanel";
import {
  createAutomationsApi,
  describeSchedule,
  runDuration,
  type Automation,
  type AutomationsApi,
  type Catalog,
  type Run,
  type RunLine,
  type RunnerState,
} from "./automationsApi";
import { RunNowDialog } from "./RunNowDialog";
import { SkillsPane } from "./SkillsPane";

/**
 * What runs on the agent by itself: the automations with their last run, the skills they run, and the runs with how
 * each ended. Above them, whether the runner on the server is asking for work at all.
 */

type Pane = "automations" | "skills" | "runs";
const NO_AUTOMATIONS: Automation[] = [];
const NO_RUNS: RunLine[] = [];
const NO_CATALOG: Catalog = { skills: [], tools: [], styles: [] };
const PANES: { id: Pane; label: string }[] = [
  { id: "automations", label: "Automations" },
  { id: "skills", label: "Skills" },
  { id: "runs", label: "Runs" },
];

const at = (iso: string | null | undefined) => (iso ? formatInstant(new Date(iso).getTime() / 1000) : "—");

const STATUS_TONE: Record<RunLine["status"], string> = {
  queued: "text-ink-muted",
  running: "text-primary",
  completed: "text-up",
  failed: "text-critical",
  cancelled: "text-ink-muted",
  expired: "text-critical",
};

function Status({ run }: { run: RunLine }) {
  return (
    <span className={STATUS_TONE[run.status]}>
      {run.status}
      {run.reason ? ` — ${run.reason}` : ""}
    </span>
  );
}

function RunnerBanner({ state }: { state: RunnerState }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
      {state.runner_connected ? (
        <span>runner connected · last asked {at(state.last_claim_at)}</span>
      ) : (
        <span role="alert" className="text-critical">
          The runner on the agent is not asking for work (last asked {at(state.last_claim_at)}): runs wait in the queue
          and expire.
        </span>
      )}
      <span>
        {state.queued} queued · {state.running} running · {state.today}/{state.max_runs_per_day} today
      </span>
    </div>
  );
}

function RunDetail({ api, id }: { api: AutomationsApi; id: number }) {
  const run = useRead<Run | null>({
    key: ["automations", "run", id],
    read: (signal) => api.readRun(id, signal),
    initial: null,
    fallbackMessage: "could not read the run",
  });
  if (!run.value) return run.status === "error" ? <p className="text-xs text-critical">{run.error}</p> : null;
  const value = run.value;
  return (
    <div className="space-y-1 rounded border border-border p-2 text-xs text-ink-muted">
      <div>input: <code>{JSON.stringify(value.input)}</code></div>
      {value.skill_name && <div>skill {value.skill_name} rev {value.skill_revision}</div>}
      {value.summary && <p className="whitespace-pre-wrap text-ink">{value.summary}</p>}
      {value.artifacts.map((a) => (
        <Link key={a.id} className="mr-3 text-accent underline" to={`/artifacts?id=${a.id}`}>
          {a.title}
        </Link>
      ))}
    </div>
  );
}

function RunsPane({ api, runs, reload }: { api: AutomationsApi; runs: RunLine[]; reload(): void }) {
  const [open, setOpen] = useState<number | null>(null);
  const [cancelling, setCancelling] = useState<RunLine | null>(null);
  const now = new Date();
  return (
    <>
      {runs.length === 0 && <p className="text-sm text-ink-muted">No runs yet.</p>}
      <table className="w-full text-left text-sm" aria-label="Runs">
        <tbody>
          {runs.map((run) => (
            <tr key={run.id} className="border-b border-border align-top">
              <td className="py-1 pr-3">
                <button type="button" className="text-ink hover:underline" onClick={() => setOpen(open === run.id ? null : run.id)}>
                  #{run.id} {run.automation}
                </button>
                {open === run.id && <RunDetail api={api} id={run.id} />}
              </td>
              <td className="py-1 pr-3 text-xs text-ink-muted">{run.source}</td>
              <td className="py-1 pr-3 text-xs"><Status run={run} /></td>
              <td className="py-1 pr-3 text-xs text-ink-muted">{at(run.queued_at)}</td>
              <td className="py-1 pr-3 text-xs text-ink-muted">{runDuration(run, now) ?? ""}</td>
              <td className="py-1 text-right">
                {(run.status === "queued" || run.status === "running") && (
                  <Button size="2xs" tone="critical" onClick={() => setCancelling(run)}>Cancel</Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {cancelling && (
        <ConfirmDialog
          title={`Cancel run #${cancelling.id}`}
          confirmLabel="Cancel the run"
          cancelLabel="Keep it"
          busyLabel="Cancelling…"
          tone="danger"
          fallbackError="the run could not be cancelled"
          onConfirm={async () => {
            await api.cancel(cancelling.id, new AbortController().signal);
            reload();
          }}
          onClose={() => setCancelling(null)}
        >
          <p className="text-sm text-ink">
            {cancelling.status === "queued"
              ? "It will never start."
              : "It is marked cancelled; the process already running on the agent is not stopped and may still save."}
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}

export function AutomationsView({ api }: { api?: AutomationsApi } = {}) {
  const client = useMemo(
    () => api ?? createAutomationsApi(resolveEndpoints().automationsHttp, workbenchIdentity),
    [api],
  );
  const [pane, setPane] = useState<Pane>("automations");
  const [editing, setEditing] = useState<Automation | "new" | null>(null);
  const [running, setRunning] = useState<Automation | null>(null);
  const [removing, setRemoving] = useState<Automation | null>(null);
  const [asking, setAsking] = useState<string | null>(null);

  const state = useRead<RunnerState | null | undefined>({
    key: ["automations", "state"],
    read: (signal) => client.state(signal),
    initial: undefined,
    fallbackMessage: "could not read the runner's state",
    pollMs: 30_000,
  });
  // `useRead` hands back its initial value for a null answer, so "no package" is a ready read with nothing in it.
  const present = !(state.status === "ready" && !state.value);
  const automations = useRead<Automation[]>({
    key: ["automations", "list"],
    read: (signal) => client.automations(signal),
    initial: NO_AUTOMATIONS,
    enabled: present,
    fallbackMessage: "could not read the automations",
    pollMs: 30_000,
  });
  const runs = useRead<RunLine[]>({
    key: ["automations", "runs"],
    read: (signal) => client.runs(signal),
    initial: NO_RUNS,
    enabled: present && pane === "runs",
    fallbackMessage: "could not read the runs",
    pollMs: 15_000,
  });
  const catalog = useRead<Catalog>({
    key: ["automations", "catalog"],
    read: (signal) => client.catalog(signal),
    initial: NO_CATALOG,
    enabled: present && editing !== null,
    fallbackMessage: "could not read the catalogue",
  });

  if (!present) {
    return (
      <section className="p-4 text-sm text-ink-muted">
        The workbench has no automations package: AUTOMATIONS_DATABASE_URL is not set, so nothing runs on the agent.
      </section>
    );
  }

  function changed() {
    automations.reload();
    runs.reload();
    state.reload();
  }

  async function toggle(automation: Automation) {
    const { name, last_run: _last, updated_at: _at, open_questions: _open, ...rest } = automation;
    await client.save(name, { ...rest, enabled: !automation.enabled }, new AbortController().signal);
    changed();
  }

  return (
    <section className="flex h-full min-h-0 flex-col gap-3 p-4">
      <header className="flex flex-wrap items-center gap-3">
        <div role="tablist" className="flex gap-1">
          {PANES.map((p) => (
            <Button key={p.id} role="tab" aria-selected={pane === p.id} tone={pane === p.id ? "primary" : "quiet"}
              onClick={() => setPane(p.id)}>
              {p.label}
            </Button>
          ))}
        </div>
        {state.value && <RunnerBanner state={state.value} />}
        {state.status === "error" && <UnreachableNotice onRetry={state.reload}>{state.error}</UnreachableNotice>}
      </header>

      {pane === "automations" && (
        <div className="min-h-0 flex-1 overflow-y-auto">
          <div className="mb-2">
            <Button tone="primary" onClick={() => setEditing("new")}>New automation</Button>
          </div>
          {automations.status === "error" && (
            <UnreachableNotice onRetry={automations.reload}>{automations.error}</UnreachableNotice>
          )}
          {automations.status === "ready" && automations.value.length === 0 && (
            <p className="text-sm text-ink-muted">No automations yet. One runs a skill with an input, by hand or on a schedule.</p>
          )}
          <table className="w-full text-left text-sm" aria-label="Automations">
            <tbody>
              {automations.value.map((a) => (
                <Fragment key={a.name}>
                <tr className="border-b border-border align-top">
                  <td className="py-2 pr-3">
                    <span className={a.enabled ? "text-ink" : "text-ink-faint line-through"}>{a.name}</span>
                    {a.open_questions > 0 && (
                      <span className="ml-2 rounded bg-primary-soft px-1.5 text-xs text-primary">
                        {a.open_questions} open {a.open_questions === 1 ? "question" : "questions"}
                      </span>
                    )}
                    <span className="block text-xs text-ink-faint">skill {a.skill}</span>
                  </td>
                  <td className="py-2 pr-3 text-xs text-ink-muted">{describeSchedule(a.schedule)}</td>
                  <td className="py-2 pr-3 text-xs">
                    {a.last_run ? (
                      <>
                        <Status run={a.last_run} />
                        <span className="block text-ink-faint">{at(a.last_run.finished_at ?? a.last_run.queued_at)}</span>
                      </>
                    ) : (
                      <span className="text-ink-faint">never run</span>
                    )}
                  </td>
                  <td className="py-2 text-right whitespace-nowrap">
                    <Button size="xs" tone={asking === a.name ? "primary" : "muted"} aria-expanded={asking === a.name}
                      onClick={() => setAsking(asking === a.name ? null : a.name)}>Questions</Button>{" "}
                    <Button size="xs" disabled={!a.enabled} onClick={() => setRunning(a)}>Run now</Button>{" "}
                    <Button size="xs" tone="muted" onClick={() => void toggle(a)}>{a.enabled ? "Disable" : "Enable"}</Button>{" "}
                    <Button size="xs" tone="muted" onClick={() => setEditing(a)}>Edit</Button>{" "}
                    <Button size="xs" tone="critical" onClick={() => setRemoving(a)}>Delete</Button>
                  </td>
                </tr>
                {asking === a.name && (
                  <tr className="border-b border-border">
                    <td colSpan={4} className="py-2">
                      <QuestionsPanel api={client} of={{ automation: a.name }} onChanged={automations.reload} />
                    </td>
                  </tr>
                )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pane === "skills" && <SkillsPane api={client} />}

      {pane === "runs" && (
        <div className="min-h-0 flex-1 overflow-y-auto">
          {runs.status === "error" && <UnreachableNotice onRetry={runs.reload}>{runs.error}</UnreachableNotice>}
          <RunsPane api={client} runs={runs.value} reload={changed} />
        </div>
      )}

      {editing !== null && catalog.status === "ready" && (
        <AutomationForm
          api={client}
          catalog={catalog.value}
          existing={editing === "new" ? null : editing}
          onSaved={changed}
          onClose={() => setEditing(null)}
        />
      )}
      {running && (
        <RunNowDialog
          api={client}
          automation={running}
          onStarted={() => {
            changed();
            setPane("runs");
          }}
          onClose={() => setRunning(null)}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Delete ${removing.name}`}
          confirmLabel="Delete"
          busyLabel="Deleting…"
          tone="danger"
          fallbackError="the automation could not be deleted"
          onConfirm={async () => {
            await client.remove(removing.name, new AbortController().signal);
            changed();
          }}
          onClose={() => setRemoving(null)}
        >
          <p className="text-sm text-ink">
            “{removing.name}” goes; its runs stay in the history, and any still waiting are cancelled.
          </p>
        </ConfirmDialog>
      )}
    </section>
  );
}
