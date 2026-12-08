// Automatyka: what works on the operator's behalf — alerts and their rules, strategies' reports, teams' runs, automations.
// Everything here is for an admin; a viewer never reaches this tab.
import { Ionicons } from "@expo/vector-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { Pressable, Switch, Text, View } from "react-native";
import { useApp } from "../app-context.tsx";
import type { Authenticate } from "../access/guard.ts";
import { AutomationsPane } from "../automations/AutomationsPane.tsx";
import type { Http } from "../api/http.ts";
import { RemoveRuleSheet, RuleSheet } from "../alerts/RuleSheet.tsx";
import { authorBadge, channelsOf, describeSource, lastValueOf, type Catalog } from "../alerts/form.ts";
import { useRuleTarget } from "../alerts/ruleTarget.ts";
import { Row, Reading, Segmented, SectionTitle, useRead } from "../components/lists.tsx";
import { Button, Page } from "../components/ui.tsx";
import type { components as Alerts } from "../data/contract.alerts.generated.ts";
import type { components as Strategies } from "../data/contract.strategies.generated.ts";
import type { components as Teams } from "../data/contract.teams.generated.ts";
import { writeErrorText } from "../query.ts";
import { colors, space, type } from "../theme.ts";
import { clock, dayAndClock, isToday, num, pct, sparkline } from "./format.ts";

type Rule = Alerts["schemas"]["RuleOut"];
type History = Alerts["schemas"]["HistoryOut"];
type Strategy = Strategies["schemas"]["StrategyOut"];
type RunSummary = Strategies["schemas"]["RunSummaryOut"];
type Run = Strategies["schemas"]["RunOut"];
type Trades = Strategies["schemas"]["TradesPageOut"];
type Team = Teams["schemas"]["TeamOut"];
type TeamRun = Teams["schemas"]["RunOut"];

const FIRE_TONE = { delivered: colors.up, pending: colors.warn, refused: colors.down, abandoned: colors.down, throttled: colors.muted, undeliverable: colors.down } as const;

/** `wanted`: a rule a push asked for, opened once the list holds it. */
function AlertsPane({ http, now, wanted, onOpened }: { http: Http; now: () => Date; wanted: number | null; onOpened(): void }) {
  const client = useQueryClient();
  const rules = useRead<Rule[]>(http, "/alerts/rules");
  // One read for every rule's history, so today's list appears whole and not rule by rule.
  const fires = useQuery({
    queryKey: ["read", http.base, "fires", (rules.data ?? []).map((r) => r.id).join(",")],
    enabled: rules.data !== undefined,
    queryFn: async ({ signal }) => {
      const found = await Promise.all((rules.data ?? []).slice(0, 30).map(async (rule) => ({ rule, history: await http.json<History>(`/alerts/rules/${rule.id}/history`, { signal }) })));
      return found.flatMap(({ rule, history }) => history.fires.map((fire) => ({ rule, fire })));
    },
  });
  // `undefined`: no sheet; `null`: a new rule.
  const [editing, setEditing] = useState<Rule | null | undefined>(undefined);
  const [notice, setNotice] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Rule | null>(null);
  const catalog = useRead<Catalog>(http, editing === undefined ? null : "/alerts/catalog");
  const toggle = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => http.json<Rule>(`/alerts/rules/${id}`, { method: "PATCH", body: { enabled } }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["read", http.base, "/alerts/rules"] }),
  });

  useEffect(() => {
    if (wanted === null || rules.data === undefined) return;
    const found = rules.data.find((one) => one.id === wanted);
    setNotice(found === undefined ? `Reguły ${wanted} już nie ma.` : null);
    if (found !== undefined) setEditing(found);
    onOpened();
  }, [wanted, rules.data, onOpened]);

  const today = (fires.data ?? []).filter(({ fire }) => isToday(fire.at, now()));
  today.sort((a, b) => b.fire.at.localeCompare(a.fire.at));

  return (
    <Reading query={rules}>
      {(list) => (
        <>
          <SectionTitle>Dziś</SectionTitle>
          {today.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Dziś nic nie zadziałało.</Text> : null}
          {today.map(({ rule, fire }) => (
            <Row key={`${rule.id}-${fire.at}`} title={fire.text} meta={`${clock(fire.at)} · ${rule.name}${fire.push_state === null ? "" : ` · push: ${fire.push_state}`}`} tone={FIRE_TONE[fire.state]} />
          ))}
          <SectionTitle>Reguły</SectionTitle>
          <Button label="Nowa reguła" onPress={() => { setNotice(null); setEditing(null); }} />
          {notice === null ? null : <Text style={{ ...type.small, color: colors.up }}>{notice}</Text>}
          {toggle.isError ? <Text accessibilityRole="alert" style={{ color: colors.down }}>{writeErrorText(toggle.error)}</Text> : null}
          {list.map((rule) => (
            <Row
              key={rule.id}
              title={rule.name}
              badge={authorBadge(rule, dayAndClock)?.label}
              tone={rule.defects.length > 0 ? colors.down : undefined}
              meta={[
                describeSource(rule.source),
                lastValueOf(rule, now())?.text,
                channelsOf(rule),
                rule.defects[0]?.message ?? (rule.enabled ? (rule.last_fired_at === null ? "nie odpaliła" : `ostatnio ${dayAndClock(rule.last_fired_at)}`) : (rule.disabled_reason ?? "wyłączona")),
              ].filter(Boolean).join(" · ")}
              onPress={() => { setNotice(null); setEditing(rule); }}
              right={
                <View style={{ flexDirection: "row", alignItems: "center", gap: space.xs }}>
                  <Switch accessibilityLabel={`Reguła ${rule.name}`} value={rule.enabled} onValueChange={(enabled) => toggle.mutate({ id: rule.id, enabled })} />
                  {/* On the row, not only in the sheet: the operator prunes the list by scanning it, as with Polymarket's events. */}
                  <Pressable accessibilityRole="button" accessibilityLabel={`Usuń regułę ${rule.name}`} onPress={() => { setNotice(null); setRemoving(rule); }} hitSlop={8} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>
                    <Ionicons name="trash-outline" size={22} color={colors.down} />
                  </Pressable>
                </View>
              }
            />
          ))}
          {removing === null ? null : (
            <RemoveRuleSheet
              http={http}
              rule={removing}
              onClose={() => setRemoving(null)}
              onDone={(said) => {
                setRemoving(null);
                setNotice(said);
                void client.invalidateQueries({ queryKey: ["read", http.base, "/alerts/rules"] });
              }}
            />
          )}
          {editing === undefined ? null : catalog.data === undefined ? (
            catalog.isError ? <Text accessibilityRole="alert" style={{ color: colors.down }}>{`Katalog alertów nie dał się odczytać: ${writeErrorText(catalog.error)}`}</Text> : <Text style={{ ...type.small, color: colors.muted }}>Czytam katalog…</Text>
          ) : (
            <RuleSheet
              http={http}
              catalog={catalog.data}
              rule={editing}
              now={now}
              onClose={() => setEditing(undefined)}
              onDone={(said) => {
                setEditing(undefined);
                setNotice(said);
                void client.invalidateQueries({ queryKey: ["read", http.base, "/alerts/rules"] });
              }}
            />
          )}
        </>
      )}
    </Reading>
  );
}

function Curve({ points }: { points: [number, number | null][] }) {
  const heights = sparkline(points, 60);
  return (
    <View accessibilityLabel="Krzywa kapitału" style={{ flexDirection: "row", alignItems: "flex-end", height: 72, gap: 1, backgroundColor: colors.surface, borderRadius: 12, padding: space.s }}>
      {heights.map((h, i) => <View key={i} style={{ flex: 1, height: 4 + h * 60, backgroundColor: colors.accent, borderRadius: 1 }} />)}
    </View>
  );
}

function StrategyDetail({ http, strategy, onBack }: { http: Http; strategy: Strategy; onBack(): void }) {
  const runs = useRead<RunSummary[]>(http, `/strategies/runs?strategy_id=${strategy.id}&limit=5`);
  const latest = runs.data?.find((r) => r.status === "done") ?? null;
  const run = useRead<Run>(http, latest === null ? null : `/strategies/runs/${latest.id}`);
  const count = useRead<Trades>(http, latest === null ? null : `/strategies/runs/${latest.id}/trades?limit=1`);
  const total = count.data?.total ?? null;
  const recent = useRead<Trades>(http, latest === null || total === null ? null : `/strategies/runs/${latest.id}/trades?offset=${Math.max(0, total - 5)}&limit=5`);
  const report = run.data?.report ?? null;

  return (
    <View style={{ padding: space.l, gap: space.s }}>
      <Button label="‹ Strategie" tone="plain" onPress={onBack} />
      <Text accessibilityRole="header" style={{ ...type.heading, color: colors.text }}>{strategy.name}</Text>
      <Text style={{ ...type.small, color: colors.muted }}>{strategy.symbol} · {strategy.timeframe} · rewizja {strategy.latest_revision}</Text>
      {latest === null ? <Text style={{ ...type.body, color: colors.muted }}>Brak zakończonego badania.</Text> : null}
      {report === null ? null : (
        <>
          {report.equity === null ? null : <Curve points={report.equity} />}
          <Row title="Zwrot" meta={`roczny ${pct(report.annual_return_pct)} · maks. obsunięcie ${pct(report.max_drawdown_pct)}`} right={<Text style={{ color: (report.return_pct ?? 0) >= 0 ? colors.up : colors.down, fontWeight: "700" }}>{pct(report.return_pct)}</Text>} />
          <Row title="Sharpe" meta={`transakcji ${report.trades} · trafność ${pct(report.win_rate === null ? null : report.win_rate * 100, 0)} · PF ${num(report.profit_factor)}`} right={<Text style={{ color: colors.text, fontWeight: "700" }}>{num(report.sharpe)}</Text>} />
        </>
      )}
      <SectionTitle>Ostatnie transakcje</SectionTitle>
      {(recent.data?.trades ?? []).slice().reverse().map((t) => (
        <Row key={t.seq} title={`${t.side === "long" ? "Long" : "Short"} ${t.entry_price} → ${t.exit_price}`} meta={`${dayAndClock(t.exit_time)} · ${t.exit_reason}`} right={<Text style={{ color: t.result_money >= 0 ? colors.up : colors.down, fontWeight: "700" }}>{num(t.result_money)}</Text>} />
      ))}
    </View>
  );
}

function StrategiesPane({ http }: { http: Http }) {
  const list = useRead<Strategy[]>(http, "/strategies/strategies");
  const [picked, setPicked] = useState<Strategy | null>(null);
  if (picked !== null) return <StrategyDetail http={http} strategy={picked} onBack={() => setPicked(null)} />;
  return (
    <Reading query={list}>
      {(strategies) =>
        strategies.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Brak strategii.</Text> : strategies.map((s) => <Row key={s.id} title={s.name} meta={`${s.symbol} · ${s.timeframe}`} onPress={() => setPicked(s)} />)
      }
    </Reading>
  );
}

function TeamRuns({ http, team }: { http: Http; team: Team }) {
  const client = useQueryClient();
  const runs = useRead<TeamRun[]>(http, `/teams/${team.id}/runs`);
  const start = useMutation({
    mutationFn: () => http.json<TeamRun>(`/teams/${team.id}/runs`, { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["read", http.base, `/teams/${team.id}/runs`] }),
  });
  return (
    <View style={{ gap: space.s }}>
      <Row title={team.name} meta={team.description} right={<Button label="Uruchom" disabled={start.isPending} onPress={() => start.mutate()} />} />
      {start.isError ? <Text accessibilityRole="alert" style={{ color: colors.down }}>{writeErrorText(start.error)}</Text> : null}
      <Reading query={runs}>
        {(list) => list.slice(0, 5).map((r) => <Row key={r.id} title={`Uruchomienie #${r.id}`} meta={`${dayAndClock(r.created_at)}${r.stopped_reason === null ? "" : ` · ${r.stopped_reason}`}`} right={<Text style={{ color: r.status === "completed" ? colors.up : r.status === "failed" ? colors.down : colors.warn }}>{r.status}</Text>} />)}
      </Reading>
    </View>
  );
}

function TeamsPane({ http }: { http: Http }) {
  const teams = useRead<Team[]>(http, "/teams");
  return (
    <Reading query={teams}>
      {(list) => (list.filter((t) => t.archived_at === null).length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Brak zespołów.</Text> : list.filter((t) => t.archived_at === null).map((t) => <TeamRuns key={t.id} http={http} team={t} />))}
    </Reading>
  );
}

type Pane = "alerts" | "strategies" | "teams" | "automations";

export function SignalsScreen({ authenticate }: { authenticate?: Authenticate } = {}) {
  const { workbench, now } = useApp();
  const [pane, setPane] = useState<Pane>("alerts");
  const [wanted, setWanted] = useState<number | null>(null);
  useRuleTarget(
    useCallback((ruleId: number | null) => {
      setPane("alerts");
      setWanted(ruleId);
    }, []),
  );
  const opened = useCallback(() => setWanted(null), []);
  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <Segmented<Pane>
        fit
        value={pane}
        onChange={setPane}
        options={[
          { value: "alerts", label: "Alerty" },
          { value: "strategies", label: "Strategie" },
          { value: "teams", label: "Zespoły" },
          { value: "automations", label: "Automatyzacje" },
        ]}
      />
      <View style={{ flex: 1 }}>
        {pane === "alerts" ? (
          <AlertsPane http={workbench} now={now} wanted={wanted} onOpened={opened} />
        ) : pane === "strategies" ? (
          <StrategiesPane http={workbench} />
        ) : pane === "teams" ? (
          <TeamsPane http={workbench} />
        ) : (
          <AutomationsPane http={workbench} writable authenticate={authenticate} />
        )}
      </View>
    </Page>
  );
}
