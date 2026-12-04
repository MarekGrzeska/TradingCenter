// What the role lets the screens show (the door enforces it; the screens only do not offer what would be refused). A
// `viewer` sees the archives and nothing else; an `admin` sees all five tabs; a person with neither has no access.
export type TabName = "market" | "account" | "agent" | "signals" | "archives";

export const ALL_TABS: TabName[] = ["market", "account", "agent", "signals", "archives"];

export interface Me {
  roles: string[];
  person: string;
}

export function tabsFor(roles: readonly string[]): TabName[] {
  if (roles.includes("admin")) return ALL_TABS;
  if (roles.includes("viewer")) return ["archives"];
  return [];
}

/** Whether this person may write at all; a viewer reads the archives and is offered no action that would be refused. */
export const canWrite = (roles: readonly string[]): boolean => roles.includes("admin");
