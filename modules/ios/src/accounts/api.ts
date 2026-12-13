// The accounts as the gateways answer them. The phone reads them and has exactly two writes — switching the active demo
// account and closing everything on the live one — and no function here places, amends or closes a single order.
import type { Http } from "../api/http.ts";

export interface Account {
  id: string;
  name: string;
  currency: string;
  balance: number;
  available: number;
  pnl: number;
  /** The one orders act on. Exactly one demo account carries it. */
  active: boolean;
}

export interface Position {
  id: string;
  symbol: string;
  direction: string;
  size: number;
  openLevel: number | null;
  pnl: number | null;
  currency: string | null;
}

export interface WorkingOrder {
  id: string;
  symbol: string;
  direction: string;
  size: number;
  orderType: string;
  level: number | null;
}

export interface CloseAllItem {
  kind: "position" | "working_order";
  id: string;
  symbol: string | null;
  /** The gateway's word: CLOSED, CANCELLED, REJECTED, or PENDING when the outcome is not known. */
  status: string;
  reason: string | null;
}

interface RawAccount {
  id: string;
  name: string;
  currency: string;
  balance: number;
  available: number;
  pnl: number;
  active?: boolean;
}
interface RawPosition {
  id: string;
  symbol: string;
  direction: string;
  size: number;
  open_level: number | null;
  pnl: number | null;
  currency: string | null;
}
interface RawWorkingOrder {
  id: string;
  symbol: string;
  direction: string;
  size: number;
  order_type: string;
  level?: number | null;
}
interface RawCloseAll {
  items: { kind: "position" | "working_order"; id: string; symbol?: string | null; status: string; reason?: string | null }[];
}

const account = (raw: RawAccount): Account => ({ ...raw, active: raw.active === true });
const position = (raw: RawPosition): Position => ({
  id: raw.id,
  symbol: raw.symbol,
  direction: raw.direction,
  size: raw.size,
  openLevel: raw.open_level,
  pnl: raw.pnl,
  currency: raw.currency,
});

export interface DemoApi {
  accounts(signal: AbortSignal): Promise<Account[]>;
  /** Positions of `accountId`, or of the active one. Naming one never makes it active: the gateway keeps a session per account. */
  positions(signal: AbortSignal, accountId?: string | null): Promise<Position[]>;
  switchActive(accountId: string, signal: AbortSignal): Promise<Account>;
}

const onAccount = (accountId?: string | null) => (accountId ? { "X-Capital-Account": accountId } : undefined);

export function createDemoApi(http: Http): DemoApi {
  return {
    async accounts(signal) {
      return (await http.json<RawAccount[]>("/accounts", { signal })).map(account);
    },
    async positions(signal, accountId) {
      return (await http.json<RawPosition[]>("/positions", { signal, headers: onAccount(accountId) })).map(position);
    },
    async switchActive(accountId, signal) {
      return account(await http.json<RawAccount>("/accounts/active", { method: "PUT", body: { account_id: accountId }, signal }));
    },
  };
}

export interface LiveApi {
  /** Every account of the live login; `active` marks the one this system trades. */
  accounts(signal: AbortSignal): Promise<Account[]>;
  /** Of `accountId`, or of the traded account. Reading another never moves the one orders land on. */
  positions(signal: AbortSignal, accountId?: string | null): Promise<Position[]>;
  workingOrders(signal: AbortSignal, accountId?: string | null): Promise<WorkingOrder[]>;
  /** On the traded account only: every position closed and every working order cancelled, each with its own outcome. */
  closeAll(signal: AbortSignal): Promise<CloseAllItem[]>;
}

export function createLiveApi(http: Http): LiveApi {
  return {
    async accounts(signal) {
      return (await http.json<RawAccount[]>("/accounts?all=true", { signal })).map(account);
    },
    async positions(signal, accountId) {
      return (await http.json<RawPosition[]>("/positions", { signal, headers: onAccount(accountId) })).map(position);
    },
    async workingOrders(signal, accountId) {
      return (await http.json<RawWorkingOrder[]>("/working-orders", { signal, headers: onAccount(accountId) })).map((o) => ({
        id: o.id,
        symbol: o.symbol,
        direction: o.direction,
        size: o.size,
        orderType: o.order_type,
        level: o.level ?? null,
      }));
    },
    async closeAll(signal) {
      const raw = await http.json<RawCloseAll>("/positions/close-all", { method: "POST", signal });
      return raw.items.map((i) => ({ kind: i.kind, id: i.id, symbol: i.symbol ?? null, status: i.status, reason: i.reason ?? null }));
    },
  };
}
