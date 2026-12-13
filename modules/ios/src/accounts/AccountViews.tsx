// The pieces of the Konto screen: an account, a position, and the one confirmation that moves real money.
import { Modal, Pressable, ScrollView, Text, View } from "react-native";
import { Body, Button, Card } from "../components/ui.tsx";
import { colors, radius, space, type } from "../theme.ts";
import type { Account, CloseAllItem, Position, WorkingOrder } from "./api.ts";
import { formatMoney, formatPnl } from "./format.ts";

const pnlColor = (value: number | null) => (value === null || value === 0 ? colors.muted : value > 0 ? colors.up : colors.down);

export function AccountCard({ account, selected, onSelect, onActivate, canWrite, activeLabel = "aktywne" }: { account: Account; selected?: boolean; onSelect?(): void; onActivate?(): void; canWrite?: boolean; activeLabel?: string }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`Konto ${account.name}`} onPress={onSelect} disabled={onSelect === undefined}>
      <Card style={selected ? { borderWidth: 1, borderColor: colors.accent } : undefined}>
        <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
          <Text style={{ ...type.heading, color: colors.text }}>{account.name}</Text>
          {account.active ? <Text style={{ ...type.kicker, color: colors.accent }}>{activeLabel}</Text> : null}
        </View>
        <Text style={{ ...type.number, color: colors.text }}>{formatMoney(account.balance, account.currency)}</Text>
        <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
          <Text style={{ ...type.small, color: colors.muted }}>dostępne {formatMoney(account.available, account.currency)}</Text>
          <Text style={{ ...type.small, color: pnlColor(account.pnl) }}>{formatPnl(account.pnl, account.currency)}</Text>
        </View>
        {onActivate !== undefined && !account.active ? <Button label="Ustaw jako aktywne" tone="plain" onPress={onActivate} disabled={canWrite === false} /> : null}
      </Card>
    </Pressable>
  );
}

export function PositionRow({ position }: { position: Position }) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: space.s }} accessibilityLabel={`${position.symbol} ${position.direction}`}>
      <View>
        <Text style={{ ...type.body, color: colors.text, fontWeight: "600" }}>{position.symbol}</Text>
        <Text style={{ ...type.small, color: colors.muted }}>
          {position.direction === "BUY" ? "long" : position.direction === "SELL" ? "short" : position.direction} {position.size}
          {position.openLevel === null ? "" : ` @ ${position.openLevel}`}
        </Text>
      </View>
      <Text style={{ ...type.body, color: pnlColor(position.pnl) }}>{formatPnl(position.pnl, position.currency)}</Text>
    </View>
  );
}

export function OrderRow({ order }: { order: WorkingOrder }) {
  return (
    <View style={{ paddingVertical: space.s }}>
      <Text style={{ ...type.body, color: colors.text }}>
        {order.symbol} · {order.orderType} {order.direction.toLowerCase()} {order.size}
        {order.level === null ? "" : ` @ ${order.level}`}
      </Text>
    </View>
  );
}

const outcome = (item: CloseAllItem): { text: string; color: string } =>
  item.status === "CLOSED" || item.status === "CANCELLED" ? { text: item.status === "CLOSED" ? "zamknięta" : "anulowane", color: colors.up } : item.status === "PENDING" ? { text: "wynik nieznany", color: colors.warn } : { text: "NIE zamknięta", color: colors.down };

/** The question before closing everything on the live account, and afterwards what happened to each item. */
export function CloseAllSheet({
  visible,
  accountName,
  positions,
  orders,
  result,
  working,
  message,
  onConfirm,
  onClose,
}: {
  visible: boolean;
  /** The traded live account, named so that with several live accounts on screen there is no doubt which one closes. */
  accountName: string | null;
  positions: Position[];
  orders: WorkingOrder[];
  result: CloseAllItem[] | null;
  working: boolean;
  message: string | null;
  onConfirm(): void;
  onClose(): void;
}) {
  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={{ flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.6)" }}>
        <View style={{ backgroundColor: colors.surface, borderTopLeftRadius: radius.card, borderTopRightRadius: radius.card, padding: space.l, gap: space.m, maxHeight: "85%" }}>
          <Text style={{ ...type.kicker, color: colors.down }}>PRAWDZIWE PIENIĄDZE · KONTO LIVE{accountName === null ? "" : ` ${accountName}`}</Text>
          {result === null ? (
            <>
              <Text style={{ ...type.heading, color: colors.text }}>
                Zamknąć wszystko? {positions.length} {positions.length === 1 ? "pozycja" : "pozycji"}, {orders.length} zleceń oczekujących
              </Text>
              <ScrollView style={{ maxHeight: 280 }}>
                {positions.map((p) => (
                  <PositionRow key={p.id} position={p} />
                ))}
                {orders.map((o) => (
                  <OrderRow key={o.id} order={o} />
                ))}
              </ScrollView>
              {message !== null ? <Body>{message}</Body> : null}
              <Button label="Zamknij wszystko" tone="danger" onPress={onConfirm} disabled={working} />
              <Button label="Anuluj" tone="plain" onPress={onClose} disabled={working} />
            </>
          ) : (
            <>
              <Text style={{ ...type.heading, color: colors.text }}>Wynik</Text>
              <ScrollView style={{ maxHeight: 320 }}>
                {result.map((item) => {
                  const o = outcome(item);
                  return (
                    <View key={`${item.kind}-${item.id}`} style={{ paddingVertical: space.s }}>
                      <Text style={{ ...type.body, color: colors.text }}>
                        {item.symbol ?? item.id} · {item.kind === "position" ? "pozycja" : "zlecenie"}
                      </Text>
                      <Text style={{ ...type.small, color: o.color }}>
                        {o.text}
                        {item.reason === null ? "" : ` — ${item.reason}`}
                      </Text>
                    </View>
                  );
                })}
              </ScrollView>
              <Button label="Gotowe" tone="plain" onPress={onClose} />
            </>
          )}
        </View>
      </View>
    </Modal>
  );
}
