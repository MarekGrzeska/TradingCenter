// Konto: demo accounts and, where the build knows it, the live one. Read-only beside two writes, each behind Face ID:
// switching the active demo account, and closing everything on live. There is no order, and no way to close one position.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RefreshControl, ScrollView, Text, View } from "react-native";
import { classify } from "../api/http.ts";
import { AccountCard, CloseAllSheet, OrderRow, PositionRow } from "../accounts/AccountViews.tsx";
import type { CloseAllItem } from "../accounts/api.ts";
import { guardedWrite, WriteBlocked, type Authenticate } from "../accounts/guard.ts";
import { useDemoAccounts, useLiveAccount } from "../accounts/useAccounts.ts";
import { Body, Button, Card, Heading, Loading, Page, Problem } from "../components/ui.tsx";
import { cachedAt, isNetworkError, writeErrorText } from "../query.ts";
import { t } from "../strings.ts";
import { colors, space, type } from "../theme.ts";

export function AccountScreen({ authenticate }: { authenticate?: Authenticate }) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const demo = useDemoAccounts(selected);
  const live = useLiveAccount();
  const [note, setNote] = useState<string | null>(null);
  const [sheet, setSheet] = useState(false);
  const [working, setWorking] = useState(false);
  const [sheetMessage, setSheetMessage] = useState<string | null>(null);
  const [result, setResult] = useState<CloseAllItem[] | null>(null);

  const queries = [demo.accounts, demo.positions, live.accounts, live.positions, live.orders];
  // A failed read for want of a network is what blocks the writes: a write that cannot reach the gateway is not offered.
  const offline = queries.some((q) => q.isError && isNetworkError(q.error));
  const refreshing = queries.some((q) => q.isRefetching);
  const refresh = () => Promise.all(queries.filter((q) => q.fetchStatus !== "idle" || q.isError || q.data !== undefined).map((q) => q.refetch()));

  const activate = async (id: string, name: string) => {
    setNote(null);
    try {
      await guardedWrite({ reason: `Przełączyć aktywne konto demo na ${name}?`, offline, authenticate }, () => demo.api.switchActive(id, new AbortController().signal));
      setSelected(null);
      await queryClient.invalidateQueries({ queryKey: ["demo"] });
    } catch (error) {
      setNote(error instanceof WriteBlocked ? error.message : writeErrorText(error));
    }
  };

  const closeAll = async () => {
    if (live.api === null) return;
    setWorking(true);
    setSheetMessage(null);
    try {
      const items = await guardedWrite({ reason: "Zamknąć wszystko na koncie live?", offline, authenticate }, () => live.api!.closeAll(new AbortController().signal));
      setResult(items);
      await queryClient.invalidateQueries({ queryKey: ["live"] });
    } catch (error) {
      setSheetMessage(error instanceof WriteBlocked ? `${error.message}${error.why === "denied" ? " Nic nie zamknięto." : ""}` : `${writeErrorText(error)} Nic nie wiadomo o skutku — sprawdź pozycje.`);
    } finally {
      setWorking(false);
    }
  };

  const closeSheet = () => {
    setSheet(false);
    setResult(null);
    setSheetMessage(null);
  };

  if (demo.accounts.isPending && demo.accounts.fetchStatus !== "idle") return <Loading />;
  const stale = cachedAt(demo.accounts);
  const livePositions = live.positions.data ?? [];
  const liveOrders = live.orders.data ?? [];

  return (
    <Page style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={{ padding: space.l, gap: space.m }} refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => void refresh()} tintColor={colors.accent} />}>
        <Heading>{t.tabs.account}</Heading>
        {stale !== null ? <Body muted>{t.offline.cached(new Date(stale).toLocaleTimeString("pl-PL"))}</Body> : null}
        {demo.accounts.isError && stale === null ? <Problem kind={classify(demo.accounts.error)} onRetry={() => void demo.accounts.refetch()} /> : null}
        {note !== null ? <Body>{note}</Body> : null}

        <Text style={{ ...type.kicker, color: colors.muted }}>DEMO</Text>
        {(demo.accounts.data ?? []).map((account) => (
          <AccountCard
            key={account.id}
            account={account}
            selected={demo.chosen === account.id}
            onSelect={() => setSelected(account.id)}
            onActivate={() => void activate(account.id, account.name)}
            canWrite={!offline}
          />
        ))}
        <Card>
          <Text style={{ ...type.heading, color: colors.text }}>Otwarte pozycje</Text>
          {(demo.positions.data ?? []).length === 0 ? <Body muted>Brak otwartych pozycji.</Body> : null}
          {(demo.positions.data ?? []).map((p) => (
            <PositionRow key={p.id} position={p} />
          ))}
        </Card>

        {live.api !== null ? (
          <>
            <Text style={{ ...type.kicker, color: colors.down }}>LIVE · PRAWDZIWE PIENIĄDZE</Text>
            {live.accounts.isError ? <Problem kind={classify(live.accounts.error)} onRetry={() => void live.accounts.refetch()} /> : null}
            {(live.accounts.data ?? []).map((account) => (
              <AccountCard key={account.id} account={account} />
            ))}
            <Card>
              <Text style={{ ...type.heading, color: colors.text }}>Pozycje i zlecenia</Text>
              {livePositions.length + liveOrders.length === 0 ? <Body muted>Brak pozycji i zleceń oczekujących.</Body> : null}
              {livePositions.map((p) => (
                <PositionRow key={p.id} position={p} />
              ))}
              {liveOrders.map((o) => (
                <OrderRow key={o.id} order={o} />
              ))}
            </Card>
            <View>
              <Button
                label="Zamknij wszystko"
                tone="danger"
                disabled={offline || livePositions.length + liveOrders.length === 0}
                onPress={() => setSheet(true)}
              />
            </View>
          </>
        ) : null}
      </ScrollView>
      <CloseAllSheet visible={sheet} positions={livePositions} orders={liveOrders} result={result} working={working} message={sheetMessage} onConfirm={() => void closeAll()} onClose={closeSheet} />
    </Page>
  );
}
