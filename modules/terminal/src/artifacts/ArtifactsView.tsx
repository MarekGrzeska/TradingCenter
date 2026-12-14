import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { MessageBody } from "../agent/MessageBody";
import { resolveEndpoints } from "../data/config";
import { workbenchIdentity } from "../data/marketData";
import { useRead } from "../data/query";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { formatBytes, formatInstant } from "../ui/formatTime";
import { createAutomationsApi, type QuestionsApi } from "../automations/automationsApi";
import { QuestionsPanel } from "../automations/QuestionsPanel";
import { UnreachableNotice } from "../ui/UnreachableNotice";
import {
  createArtifactsApi,
  type ArtifactItem,
  type ArtifactPage,
  type ArtifactsApi,
  type Collection,
} from "./artifactsApi";
import { PREVIEW_SANDBOX, previewDocument } from "./preview";

/**
 * What runs and the operator's agent saved: newest first, narrowed by collection, automation and words in the title or
 * summary — all by the package, never on the page already read — the one chosen shown beside the list. The address carries the artifact (`?id=`), so a link from a notification opens it. A body is shown only in a
 * frame that runs nothing and reaches nothing.
 */

const NO_PAGE: ArtifactPage = { present: true, items: [], nextBefore: null };
const NO_COLLECTIONS: Collection[] = [];
const NO_AUTOMATIONS: string[] = [];

const AUTHOR: Record<ArtifactItem["author"], string> = { run: "run", agent: "agent", operator: "operator" };

export function ArtifactsView({ api, questions }: { api?: ArtifactsApi; questions?: QuestionsApi } = {}) {
  const client = useMemo(
    () => api ?? createArtifactsApi(resolveEndpoints().automationsHttp, workbenchIdentity),
    [api],
  );
  const asked = useMemo(
    () => questions ?? createAutomationsApi(resolveEndpoints().automationsHttp, workbenchIdentity),
    [questions],
  );
  const [params, setParams] = useSearchParams();
  const selected = Number(params.get("id")) || null;
  const [collection, setCollection] = useState<string | null>(null);
  const [automation, setAutomation] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  // The cursors of the pages already passed, so "newer" goes back one without asking the server where it was.
  const [cursors, setCursors] = useState<number[]>([]);
  const before = cursors.at(-1) ?? null;
  const [removing, setRemoving] = useState<ArtifactItem | null>(null);

  const collections = useRead<Collection[]>({
    key: ["artifacts", "collections"],
    read: (signal) => client.collections(signal),
    initial: NO_COLLECTIONS,
    fallbackMessage: "could not read the collections",
  });
  const automations = useRead<string[]>({
    key: ["artifacts", "automations"],
    read: (signal) => client.automations(signal),
    initial: NO_AUTOMATIONS,
    fallbackMessage: "could not read the automations",
  });
  const page = useRead<ArtifactPage>({
    key: ["artifacts", "list", { q, collection, automation, before }],
    read: (signal) => client.list({ q, collection, automation, before }, signal),
    initial: NO_PAGE,
    fallbackMessage: "could not read the artifacts",
  });
  const opened = useRead<{ item: ArtifactItem; body: string } | null>({
    key: ["artifacts", "body", selected],
    read: (signal) => (selected === null ? Promise.resolve(null) : client.read(selected, signal)),
    enabled: selected !== null,
    initial: null,
    fallbackMessage: "could not open the artifact",
    onFailure: "forget",
  });

  function open(id: number | null) {
    setParams(id === null ? {} : { id: String(id) });
  }

  function narrow(next: { q?: string; collection?: string | null; automation?: string | null }) {
    if (next.q !== undefined) setQ(next.q);
    if (next.collection !== undefined) setCollection(next.collection);
    if (next.automation !== undefined) setAutomation(next.automation);
    setCursors([]);
  }

  if (page.status === "ready" && !page.value.present) {
    return (
      <section className="p-4 text-sm text-ink-muted">
        The workbench has no automations package: AUTOMATIONS_DATABASE_URL is not set, so there are no artifacts to show.
      </section>
    );
  }

  return (
    <section className="flex h-full min-h-0 gap-4 p-4">
      <div className="flex w-96 min-w-0 shrink-0 flex-col gap-3">
        <header className="flex items-center gap-2">
          <label className="text-xs text-ink-muted" htmlFor="artifact-collection">
            Collection
          </label>
          <select
            id="artifact-collection"
            className="min-w-0 flex-1 rounded border border-border bg-panel px-2 py-1 text-sm text-ink"
            value={collection ?? ""}
            onChange={(event) => narrow({ collection: event.target.value || null })}
          >
            <option value="">All</option>
            {collections.value.map((c) => (
              <option key={c.collection} value={c.collection}>
                {c.collection} ({c.artifacts})
              </option>
            ))}
          </select>
          {automations.value.length > 0 && (
            <select
              aria-label="Automation"
              className="min-w-0 flex-1 rounded border border-border bg-panel px-2 py-1 text-sm text-ink"
              value={automation ?? ""}
              onChange={(event) => narrow({ automation: event.target.value || null })}
            >
              <option value="">Any automation</option>
              {automations.value.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          )}
        </header>
        <form
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            narrow({ q: typed });
          }}
        >
          <input
            type="search"
            maxLength={200}
            aria-label="Search titles and summaries"
            placeholder="Search titles and summaries"
            className="w-full rounded border border-border bg-panel px-2 py-1 text-sm text-ink"
            value={typed}
            onChange={(event) => {
              setTyped(event.target.value);
              if (event.target.value === "") narrow({ q: "" });
            }}
          />
        </form>
        {page.status === "error" && (
          <UnreachableNotice onRetry={page.reload}>The artifacts could not be read: {page.error}</UnreachableNotice>
        )}
        {page.status === "ready" && page.value.items.length === 0 && (
          <p className="text-sm text-ink-muted">
            {q || automation
              ? "Nothing matches."
              : `No artifacts yet${collection ? ` in ${collection}` : ""}. A run or the operator's agent saves them.`}
          </p>
        )}
        <ul className="min-h-0 flex-1 space-y-1 overflow-y-auto" aria-label="Artifacts">
          {page.value.items.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => open(item.id)}
                aria-current={item.id === selected}
                className={[
                  "w-full rounded border px-3 py-2 text-left",
                  item.id === selected ? "border-primary-line bg-primary-soft" : "border-border hover:bg-panel-strong",
                ].join(" ")}
              >
                <span className="block text-sm text-ink">{item.title}</span>
                <span className="mt-1 block text-xs text-ink-faint">
                  {formatInstant(item.createdAt.getTime() / 1000)} · {item.collection} ·{" "}
                  {item.automation ?? AUTHOR[item.author]}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <footer className="flex gap-2">
          <Button size="xs" disabled={cursors.length === 0} onClick={() => setCursors((was) => was.slice(0, -1))}>
            Newer
          </Button>
          <Button
            size="xs"
            disabled={page.value.nextBefore === null}
            onClick={() => page.value.nextBefore !== null && setCursors((was) => [...was, page.value.nextBefore!])}
          >
            Older
          </Button>
        </footer>
      </div>

      <div className="flex min-w-0 flex-1 flex-col gap-2">
        {selected === null && <p className="text-sm text-ink-muted">Choose an artifact to read it.</p>}
        {opened.status === "error" && (
          <UnreachableNotice onRetry={opened.reload}>This artifact could not be opened: {opened.error}</UnreachableNotice>
        )}
        {opened.value !== null && (
          <>
            <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h2 className="text-base text-ink">{opened.value.item.title}</h2>
              <span className="text-xs text-ink-faint">
                {formatInstant(opened.value.item.createdAt.getTime() / 1000)} · {formatBytes(opened.value.item.sizeBytes)}
              </span>
              {opened.value.item.sourceUrl && (
                <a
                  className="text-xs text-accent underline"
                  href={opened.value.item.sourceUrl}
                  target="_blank"
                  rel="noreferrer noopener"
                >
                  source
                </a>
              )}
              <Button size="xs" tone="critical" className="ml-auto" onClick={() => setRemoving(opened.value!.item)}>
                Delete
              </Button>
            </header>
            {opened.value.item.summary && <p className="text-sm text-ink-muted">{opened.value.item.summary}</p>}
            {opened.value.item.runId !== null && (
              <details className="text-sm">
                <summary className="cursor-pointer text-xs text-ink-muted">What run #{opened.value.item.runId} asked</summary>
                <div className="max-h-80 overflow-y-auto pt-2">
                  <QuestionsPanel api={asked} of={{ runId: opened.value.item.runId }} />
                </div>
              </details>
            )}
            {opened.value.item.kind === "html" ? (
              <iframe
                title={opened.value.item.title}
                className="min-h-0 w-full flex-1 rounded border border-border bg-white"
                sandbox={PREVIEW_SANDBOX}
                referrerPolicy="no-referrer"
                srcDoc={previewDocument(opened.value.body)}
              />
            ) : (
              <div className="min-h-0 flex-1 overflow-y-auto rounded border border-border p-4">
                <MessageBody text={opened.value.body} />
              </div>
            )}
          </>
        )}
      </div>

      {removing && (
        <ConfirmDialog
          title="Delete artifact"
          confirmLabel="Delete"
          busyLabel="Deleting…"
          tone="danger"
          fallbackError="the artifact could not be deleted"
          onConfirm={async () => {
            await client.remove(removing.id, new AbortController().signal);
            open(null);
            page.reload();
            collections.reload();
          }}
          onClose={() => setRemoving(null)}
        >
          <p className="text-sm text-ink">
            “{removing.title}” goes for good. Chart drawings its run left stay on the chart.
          </p>
        </ConfirmDialog>
      )}
    </section>
  );
}
