// The archive's routes under `/polymarket`, as the tab uses them — the same set the pocket manages with. Removing an event is
// the only way one leaves the list: the history-only delete the archive also offers is not used here, so nobody finds it.
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.polymarket.generated.ts";
import { mapEvent, mapGroup, type Group, type TrackedEvent, type WindowChange } from "./model.ts";

type Schemas = components["schemas"];
const BASE = "/polymarket";

export interface OutcomeChanges {
  outcomeId: number;
  windows: WindowChange[];
}

export function createPolymarketApi(http: Http) {
  return {
    async events(signal?: AbortSignal): Promise<TrackedEvent[]> {
      return (await http.json<Schemas["TrackedEventOut"][]>(`${BASE}/events`, { signal })).map(mapEvent);
    },
    async groups(signal?: AbortSignal): Promise<Group[]> {
      return (await http.json<Schemas["GroupOut"][]>(`${BASE}/groups`, { signal })).map(mapGroup);
    },
    /** One event's windows, asked for when its card is open: each window is a query per outcome. */
    async changes(providerEventId: string, signal?: AbortSignal): Promise<OutcomeChanges[]> {
      const raw = await http.json<Schemas["ChangesOut"]>(`${BASE}/events/${encodeURIComponent(providerEventId)}/changes`, { signal });
      return raw.outcomes.map((o) => ({ outcomeId: o.outcome_id, windows: o.windows.map((w) => ({ window: w.window, change: w.change, unavailable: w.unavailable })) }));
    },
    async track(reference: string, group?: string): Promise<{ title: string; alreadyTracked: boolean }> {
      const body: Schemas["TrackRequest"] = { reference, ...(group ? { group } : {}) };
      const raw = await http.json<Schemas["TrackResult"]>(`${BASE}/events`, { method: "POST", body });
      return { title: raw.event.title, alreadyTracked: raw.already_tracked };
    },
    async remove(providerEventId: string): Promise<void> {
      await http.json<unknown>(`${BASE}/events/${encodeURIComponent(providerEventId)}`, { method: "DELETE" });
    },
    /** `null` takes the event out of every group without ending its observation. */
    async assign(eventId: number, groupId: number | null): Promise<void> {
      const body: Schemas["AssignRequest"] = { group_id: groupId };
      await http.json<unknown>(`${BASE}/events/${eventId}/group`, { method: "PUT", body });
    },
    async rename(groupId: number, name: string): Promise<Group> {
      const body: Schemas["GroupRequest"] = { name };
      return mapGroup(await http.json<Schemas["GroupOut"]>(`${BASE}/groups/${groupId}`, { method: "PATCH", body }));
    },
    /** The events stay tracked with their history: ungrouped, or in `moveEventsTo` first. */
    async deleteGroup(groupId: number, moveEventsTo?: number): Promise<void> {
      await http.json<unknown>(`${BASE}/groups/${groupId}${moveEventsTo === undefined ? "" : `?move_events_to=${moveEventsTo}`}`, { method: "DELETE" });
    },
  };
}

export type PolymarketApi = ReturnType<typeof createPolymarketApi>;
