import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { agentActivity, type AgentActivityStore } from "../agent/agentActivity";
import type { AgentChatStore } from "../agent/agentChatStore";
import { setStrategyInView } from "../agent/strategyInView";
import { resolveEndpoints } from "../data/config";
import { archive, workbenchIdentity } from "../data/marketData";
import { messageOf, useRead } from "../data/query";
import type { ArchiveAdmin } from "../data/source";
import { MarketDataError } from "../data/types";
import { BackButton } from "../ui/BackButton";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { UnreachableNotice } from "../ui/UnreachableNotice";
import { afterTurn, createdDuringTurn, documentText } from "./followTurn";
import { HistoryPanel } from "./HistoryPanel";
import { collapseKey, useListView } from "./listView";
import { activeFilters, filterStrategies, groupsOf, ORIGIN_LABEL, sectionStrategies, symbolsOf, tagsOf, timeframesOf, trials } from "./order";
import {
  createStrategiesApi,
  Refused,
  SaveConflict,
  type Health,
  type LabelChange,
  type Language,
  type Draft,
  type Revision,
  type StrategiesApi,
  type StrategyItem,
} from "./strategiesApi";
import { StrategyChat } from "./StrategyChat";
import { createStrategyChatStore } from "./strategyChatStore";
import { StrategyEditor } from "./StrategyEditor";
import { BulkLabels, GROUPS_LIST_ID, LabelsPanel } from "./StrategyLabels";
import { StrategyList } from "./StrategyList";
import { StrategyListBar } from "./StrategyListBar";
import { SummaryPanel } from "./SummaryPanel";
import { useLiveValidation } from "./useLiveValidation";

/**
 * Strategies as documents (`terminal-strategies`): the operator reads what the agent wrote and the summary read back from
 * it, and corrects it by hand; runs and reports are the Backtests tab's. Beside the editor is the strategy's own
 * conversation with the agent; the terminal's panel is told which strategy is open too. Everything is read again once a
 * turn ends — the tab never interprets the agent's tool calls.
 */

const signal = () => new AbortController().signal;

const BLANK = {
  schema: 1,
  name: "Nowa strategia",
  hypothesis: "",
  notes: "",
  symbol: "US100",
  timeframe: "HOUR",
  params: {},
  let: {},
  entries: [{ side: "long", when: "", order: { type: "market" } }],
  exits: { stop: "" },
  sizing: { mode: "risk_fraction", value: 0.005 },
  limits: {},
};

/** Which strategy the chat's conversation belongs to: its id, or "new" for one begun before the strategy existed. */
type ChatOwner = { strategy: number | "new"; name: string; conversation: number | null } | null;

export function StrategiesView({
  api,
  activity = agentActivity,
  pairs = archive,
  chat: chatStore,
}: { api?: StrategiesApi; activity?: AgentActivityStore; pairs?: ArchiveAdmin; chat?: AgentChatStore } = {}) {
  const client = useMemo(() => api ?? createStrategiesApi(resolveEndpoints().strategiesHttp, workbenchIdentity), [api]);
  const chat = useMemo(() => chatStore ?? createStrategyChatStore(activity), [chatStore, activity]);
  const chatOwner = useRef<ChatOwner>(null);
  const [archived, setArchived] = useState(false);
  const [view, setView] = useListView();
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [labelFailure, setLabelFailure] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [base, setBase] = useState<Revision | null>(null);
  const [text, setText] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [newer, setNewer] = useState<number | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [params, setParams] = useSearchParams();

  const health = useRead<{ present: boolean; health: Health | null }>({
    key: ["strategies", "health"],
    read: async (s) => {
      try {
        return { present: true, health: await client.health(s) };
      } catch (cause: unknown) {
        if (cause instanceof MarketDataError && cause.kind === "not-found") return { present: false, health: null };
        throw cause;
      }
    },
    initial: { present: true, health: null },
    fallbackMessage: "nie udało się zapytać pakietu strategii",
  });
  const present = health.value.present;
  const ready = health.status === "ready" && present;

  const list = useRead<StrategyItem[]>({
    key: ["strategies", "list", archived],
    read: (s) => client.strategies(archived, s),
    initial: [],
    fallbackMessage: "nie udało się wczytać strategii",
    enabled: ready,
  });
  const language = useRead<Language | null>({
    key: ["strategies", "language"],
    read: (s) => client.language(s),
    initial: null,
    fallbackMessage: "nie udało się wczytać opisu języka",
    enabled: ready,
  });
  const symbols = useRead<string[]>({
    key: ["strategies", "symbols"],
    read: async (s) => [...new Set((await pairs.listPairs(s)).map((p) => p.symbol))].sort(),
    initial: [],
    fallbackMessage: "nie udało się wczytać instrumentów archiwum",
    enabled: ready,
  });

  const baseText = base === null ? (creating ? documentText(BLANK) : "") : documentText(base.document);
  const dirty = (base !== null || creating) && text !== baseText;
  const editing = base !== null || creating;
  const validation = useLiveValidation(client, text, ready && editing);

  // What the panel sends with a turn while this tab is on screen.
  useEffect(() => {
    setStrategyInView(
      editing ? { strategyId: base?.strategyId ?? null, revision: base?.n ?? null, draft: dirty ? text : null } : null,
    );
  }, [editing, base, dirty, text]);
  useEffect(() => () => setStrategyInView(null), []);

  function load(revision: Revision) {
    setBase(revision);
    setText(documentText(revision.document));
    setNewer(null);
  }

  async function assignConversation(strategyId: number, conversation: number, name: string) {
    try {
      await client.setConversation(strategyId, conversation, signal());
      chat.renameSession(conversation, name);
      list.reload();
    } catch {
      // The conversation stays on screen; only reopening the strategy elsewhere would start a new one.
    }
  }

  /** The strategy's own conversation, or the one begun for it while it did not exist yet, or a new one. */
  function attachChat(item: StrategyItem) {
    const owner = chatOwner.current;
    const session = chat.getSnapshot().activeSessionId;
    chatOwner.current = { strategy: item.id, name: item.name, conversation: item.conversationId };
    if (item.conversationId !== null) {
      chat.openSession(item.conversationId);
    } else if (owner?.strategy === "new" && session !== null) {
      chatOwner.current.conversation = session;
      void assignConversation(item.id, session, item.name);
    } else {
      chat.newSession();
    }
  }

  // A conversation the chat creates on its first message belongs to the strategy it was begun for.
  useEffect(() => {
    let before = chat.getSnapshot().activeSessionId;
    return chat.subscribe(() => {
      const now = chat.getSnapshot().activeSessionId;
      const created = before === null && now !== null;
      const owner = chatOwner.current;
      // The strategy's conversation was dropped (removed, or another account's): the next one the chat creates is its own.
      if (owner !== null && now === null && before !== null && owner.conversation === before) owner.conversation = null;
      before = now;
      if (!created || now === null || owner === null || owner.strategy === "new" || owner.conversation !== null) return;
      owner.conversation = now;
      void assignConversation(owner.strategy, now, owner.name);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chat]);

  async function open(id: number) {
    setFailure(null);
    setNotice(null);
    setCreating(false);
    try {
      const { item, revision } = await client.detail(id, signal());
      load(revision);
      setOpenId(id);
      attachChat(item);
      const draft = await client.draft(id, signal());
      if (draft !== null && draft.updatedAt > revision.createdAt) showDraft(draft);
    } catch (cause: unknown) {
      setFailure(messageOf(cause, "nie udało się otworzyć strategii"));
    }
  }

  // `?strategy=` is how the Backtests tab sends the operator to a run's strategy; consumed once, so the list stays the list.
  const requested = Number(params.get("strategy")) || null;
  useEffect(() => {
    if (!ready || requested === null) return;
    setParams({}, { replace: true });
    void open(requested);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, requested]);

  // The agent's draft last put into the editor: a later read showing the same `seq` is not news, and a revision the agent
  // saves while the editor still holds exactly this text replaces it rather than being reported as newer.
  const shownDraft = useRef<{ seq: number; text: string } | null>(null);

  function showDraft(draft: Draft) {
    const shown = documentText(draft.document);
    shownDraft.current = { seq: draft.seq, text: shown };
    setText(shown);
    setNewer(null);
    setNotice("Agent wpisał zmianę do edytora — jest niezapisana: zapisz ją albo porzuć.");
  }

  async function discardDraft() {
    shownDraft.current = null;
    try {
      await client.discardDraft(base?.strategyId ?? null, signal());
    } catch {
      // A draft left behind is shown again only if it is newer than the revision, so nothing is lost by failing here.
    }
  }

  // Read after every turn: the agent may have saved a revision, created a strategy or queued a run.
  const latestState = useRef({ openId, base, dirty, text, creating, list: list.value });
  latestState.current = { openId, base, dirty, text, creating, list: list.value };
  useEffect(
    () =>
      activity.subscribe(() => {
        const { openId: id, base: at, dirty, text: onScreen, creating: isNew, list: known } = latestState.current;
        // Text that is the agent's own draft is not the operator's unsaved work.
        const unsaved = dirty && onScreen !== shownDraft.current?.text;
        list.reload();
        void (async () => {
          try {
            if (id !== null && at !== null) {
              const latest = await client.revision(id, null, signal());
              const next = afterTurn({ strategyId: id, base: at.n, dirty: unsaved }, latest.n);
              if (next.kind === "load") {
                load(latest);
                shownDraft.current = null;
                setNotice(latest.author === "agent"
                    ? `Agent zapisał rewizję ${latest.n}.`
                    : latest.author === "automation"
                      ? `Automatyzacja zapisała rewizję ${latest.n}.`
                      : `Wczytano rewizję ${latest.n}.`);
              } else if (next.kind === "newer") {
                setNewer(next.revision);
              }
              const draft = await client.draft(id, signal());
              if (draft !== null && draft.seq !== shownDraft.current?.seq) showDraft(draft);
              return;
            }
            if (isNew) {
              const draft = await client.draft(null, signal());
              if (draft !== null && draft.seq !== shownDraft.current?.seq) showDraft(draft);
            }
            const now = await client.strategies(false, signal());
            const created = createdDuringTurn(new Set(known.map((s) => s.id)), now, id !== null);
            if (created !== null) {
              await open(created);
              setNotice("Agent utworzył tę strategię.");
            }
          } catch {
            // The next turn, or a click, reads again; a failed re-read must not disturb the editor.
          }
        })();
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [activity, client],
  );

  function closeEditor() {
    setOpenId(null);
    setBase(null);
    setCreating(false);
    setText("");
    setNewer(null);
    setNotice(null);
    setFailure(null);
    shownDraft.current = null;
  }

  async function save() {
    setSaving(true);
    setFailure(null);
    setNotice(null);
    try {
      const document = JSON.parse(text) as unknown;
      if (base === null) {
        const created = await client.create(document, signal());
        await open(created.strategyId);
      } else {
        const saved = await client.save(base.strategyId, document, base.n, signal());
        load(await client.revision(base.strategyId, saved.revision, signal()));
        setNotice(saved.created ? `Zapisano rewizję ${saved.revision}.` : "Treść równa ostatniej rewizji — nic nowego nie powstało.");
      }
      list.reload();
    } catch (cause: unknown) {
      if (cause instanceof SaveConflict) setNewer(cause.latest);
      else if (cause instanceof Refused) setFailure(`${cause.message} — szczegóły przy miejscach w edytorze.`);
      else setFailure(messageOf(cause, "nie udało się zapisać"));
    } finally {
      setSaving(false);
    }
  }

  async function restore(n: number) {
    if (base === null) return;
    const old = await client.revision(base.strategyId, n, signal());
    const saved = await client.save(base.strategyId, old.document, base.n, signal());
    load(await client.revision(base.strategyId, saved.revision, signal()));
    setNotice(`Rewizja ${n} przywrócona jako rewizja ${saved.revision}.`);
    list.reload();
  }

  async function act(work: () => Promise<unknown>, fallback: string) {
    setFailure(null);
    try {
      await work();
      list.reload();
    } catch (cause: unknown) {
      setFailure(messageOf(cause, fallback));
    }
  }

  /** All of them or none; a refusal is shown with the reason the package gave, and the list stays as it was. */
  async function applyLabels(ids: number[], change: LabelChange): Promise<StrategyItem[] | null> {
    setLabelFailure(null);
    try {
      const written = await client.setLabels(ids, change, signal());
      list.reload();
      return written;
    } catch (cause: unknown) {
      setLabelFailure(
        cause instanceof Refused
          ? `${cause.message}: ${cause.problems.map((p) => p.message).join("; ")}`
          : messageOf(cause, "nie udało się ustawić etykiet"),
      );
      return null;
    }
  }

  if (health.status === "ready" && !present) {
    return (
      <section className="flex h-full min-h-0 flex-col gap-3 p-4">
        <h1 className="text-base font-semibold text-ink">Strategie</h1>
        <p className="text-sm text-ink-muted">
          Ten workbench nie ma pakietu strategii: <code>STRATEGIES_DATABASE_URL</code> nie jest ustawione, więc pakiet nie jest
          częścią procesu. To działająca konfiguracja, nie awaria.
        </p>
      </section>
    );
  }

  const open_ = list.value.find((s) => s.id === openId) ?? null;
  const valid = validation.valid === true && !validation.stale;
  const { shown, hiddenRejected } = filterStrategies(list.value, view.filter);
  const sections = sectionStrategies(shown, view.by, view.sort, view.sectionOrder);
  const collapsed = new Set(
    view.collapsed.filter((k) => k.startsWith(`${view.by}:`)).map((k) => k.slice(view.by.length + 1)),
  );
  // Only what the filters leave on screen: a selection the operator can no longer see is not one they meant to change.
  const chosen = shown.filter((s) => selected.has(s.id)).map((s) => s.id);
  const nothingMatches = list.status === "ready" && list.value.length > 0 && shown.length === 0;

  return (
    <section className="flex h-full min-h-0 gap-3 p-3">
      <aside
        aria-label="Strategie"
        className={
          editing
            ? "flex w-72 shrink-0 flex-col gap-2 overflow-y-auto border-r border-border pr-3"
            : "mx-auto flex w-full max-w-[110rem] min-w-0 flex-col gap-3 overflow-y-auto"
        }
      >
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-base font-semibold text-ink">Strategie</h1>
          {list.status === "ready" && <span className="text-xs text-ink-faint">{list.value.length}</span>}
          <Button
            size="xs"
            tone="primary"
            disabled={!ready}
            onClick={() => {
              setOpenId(null);
              setBase(null);
              setCreating(true);
              setText(documentText(BLANK));
              chatOwner.current = { strategy: "new", name: "", conversation: null };
              chat.newSession();
              shownDraft.current = null;
              void client.discardDraft(null, signal()).catch(() => {});
              setNotice("Nowa strategia: opisz ją w czacie obok albo popraw szkielet.");
            }}
          >
            Nowa…
          </Button>
          {!editing && (
            <span className="text-xs text-ink-muted">Otwórz strategię albo kliknij „Nowa…” i opisz ją w czacie obok edytora.</span>
          )}
        </div>
        <StrategyListBar
          view={view}
          onChange={setView}
          groups={groupsOf(list.value)}
          tags={tagsOf(list.value)}
          symbols={symbolsOf(list.value)}
          timeframes={timeframesOf(list.value)}
          hiddenRejected={hiddenRejected}
          narrow={editing}
        />
        <label className="flex items-center gap-1 text-xs text-ink-muted">
          <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} /> zarchiwizowane
        </label>
        <datalist id={GROUPS_LIST_ID}>
          {groupsOf(list.value).map((g) => (
            <option key={g} value={g} />
          ))}
        </datalist>
        {health.error !== null && <UnreachableNotice onRetry={health.reload}>{health.error}</UnreachableNotice>}
        {list.error !== null && <p className="text-xs text-critical">{list.error}</p>}
        {list.status === "ready" && list.value.length === 0 && (
          <p className="text-xs text-ink-muted">{archived ? "Nic nie jest zarchiwizowane." : "Nie ma jeszcze strategii."}</p>
        )}
        {chosen.length > 0 && (
          <BulkLabels count={chosen.length} onApply={(change) => applyLabels(chosen, change)} onClear={() => setSelected(new Set())} />
        )}
        {labelFailure !== null && (
          <p role="alert" className="text-xs text-critical">
            {labelFailure}
          </p>
        )}
        {nothingMatches &&
          (activeFilters(view.filter).length > 0 ? (
            <p className="text-xs text-ink-muted">Żadna strategia nie pasuje: {activeFilters(view.filter).join(", ")}.</p>
          ) : (
            <p className="text-xs text-ink-muted">Wszystkie strategie są odrzucone i ukryte.</p>
          ))}
        <StrategyList
          sections={sections}
          collapsed={collapsed}
          onCollapse={(key, collapse) => {
            const at = collapseKey(view.by, key);
            setView({ collapsed: collapse ? [...view.collapsed, at] : view.collapsed.filter((k) => k !== at) });
          }}
          selected={selected}
          onSelect={(id, on) =>
            setSelected((current) => {
              const next = new Set(current);
              if (on) next.add(id);
              else next.delete(id);
              return next;
            })
          }
          openId={openId}
          wide={!editing}
          onOpen={(id) => void open(id)}
        />
      </aside>

      {editing && (
      <div className="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto">
          <>
            <header className="flex flex-wrap items-center gap-2">
              <BackButton label="Strategie" size="xs" onClick={() => (dirty ? setLeaving(true) : closeEditor())} />
              <h2 className="text-sm font-semibold text-ink">
                {base === null ? "Nowa strategia" : `${open_?.name ?? ""} · rewizja ${base.n} (${ORIGIN_LABEL[base.author]})`}
              </h2>
              {open_ !== null && <span className="text-xs text-ink-faint">{trials(open_.trials)}</span>}
              {dirty && <span className="text-xs text-warning">niezapisane zmiany</span>}
              <Button size="xs" tone="primary" disabled={!valid || !dirty || saving} onClick={() => void save()}>
                Zapisz
              </Button>
              {dirty && (
                <Button
                  size="xs"
                  tone="muted"
                  onClick={() => {
                    setText(baseText);
                    void discardDraft();
                  }}
                >
                  Porzuć zmiany
                </Button>
              )}
              {open_ !== null && (
                <Button
                  size="xs"
                  tone="muted"
                  onClick={() => void act(() => client.setArchived(open_.id, open_.archivedAt === null, signal()), "nie udało się")}
                >
                  {open_.archivedAt === null ? "Archiwizuj" : "Przywróć"}
                </Button>
              )}
            </header>
            {open_ !== null && (
              <LabelsPanel key={`${open_.id}:${open_.group ?? ""}`} item={open_} onApply={(change) => applyLabels([open_.id], change)} />
            )}
            {newer !== null && base !== null && (
              <p role="status" className="flex flex-wrap items-center gap-2 rounded bg-warning-soft px-3 py-1 text-sm text-warning">
                Istnieje nowsza rewizja {newer}. Twoje zmiany nie zostały zapisane.
                <Button size="2xs" onClick={() => void client.revision(base.strategyId, newer, signal()).then(load)}>
                  Wczytaj rewizję {newer} (porzuć moje zmiany)
                </Button>
                <Button size="2xs" tone="muted" onClick={() => setNewer(null)}>
                  Edytuj dalej
                </Button>
              </p>
            )}
            {notice !== null && <p className="text-sm text-ink-secondary">{notice}</p>}
            {failure !== null && (
              <p role="alert" className="text-sm text-critical">
                {failure}
              </p>
            )}
            {validation.failure !== null && <p className="text-xs text-critical">{validation.failure}</p>}
            <div className="grid h-[30rem] min-h-0 shrink-0 grid-cols-[minmax(0,1fr)_minmax(22rem,1fr)] gap-3">
              <StrategyEditor
                text={text}
                onChange={setText}
                checked={validation.checked}
                language={language.value}
                symbols={symbols.value}
              />
              <StrategyChat store={chat} />
            </div>
            <SummaryPanel summary={validation.summary ?? base?.summary ?? null} valid={validation.valid} stale={validation.stale && dirty} />

            {base !== null && (
              <>
                <p className="text-sm">
                  <Link className="text-primary hover:underline" to={`/backtests?strategy=${base.strategyId}`}>
                    Backtesty tej strategii →
                  </Link>
                </p>
                <HistoryPanel key={base.n} api={client} strategyId={base.strategyId} latest={base.n} onRestore={restore} />
              </>
            )}
          </>
      </div>
      )}
      {leaving && (
        <ConfirmDialog
          title="Niezapisane zmiany"
          confirmLabel="Porzuć i wróć"
          cancelLabel="Zostań"
          busyLabel="Wracam…"
          tone="danger"
          fallbackError="nie udało się wrócić do listy"
          onConfirm={async () => {
            await discardDraft();
            closeEditor();
          }}
          onClose={() => setLeaving(false)}
        >
          <p className="text-xs text-ink-secondary">Zmiany w edytorze nie zostały zapisane i przepadną.</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
