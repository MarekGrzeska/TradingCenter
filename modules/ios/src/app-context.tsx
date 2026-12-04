// What the screens need from outside: one HTTP client per back end, the configuration, the roles. Tests give fakes.
import { createContext, type ReactNode, useContext } from "react";
import type { Http } from "./api/http.ts";
import type { AppConfig } from "./config.ts";
import type { Me } from "./access/roles.ts";

export interface AppServices {
  config: AppConfig;
  workbench: Http;
  gateway: Http;
  /** The live account's gateway, when this build knows it. */
  liveGateway: Http | null;
  me: Me;
  userName: string | null;
  appVersion: string;
  signOut(): void;
  now(): Date;
}

const AppContext = createContext<AppServices | null>(null);

export function AppProvider({ value, children }: { value: AppServices; children: ReactNode }) {
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppServices {
  const app = useContext(AppContext);
  if (app === null) throw new Error("useApp outside AppProvider");
  return app;
}
