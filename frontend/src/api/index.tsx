/* Picks the PheroApi adapter once at startup from VITE_DATA_MODE (D-010) and hands it to the
   screens through React context. Default: local, so the Vercel demo keeps working with no server. */
import { createContext, useContext } from "react";
import { createLocalApi } from "./local";
import type { DataMode, PheroApi } from "./port";

export * from "./port";

export function dataMode(): DataMode {
  const mode = import.meta.env.VITE_DATA_MODE ?? "local";
  if (mode !== "local" && mode !== "api") throw new Error(`VITE_DATA_MODE must be "local" or "api", not "${mode}".`);
  return mode;
}

export function createApi(mode: DataMode = dataMode()): PheroApi {
  if (mode === "api") throw new Error("VITE_DATA_MODE=api needs the HTTP adapter, which arrives with FE-02. Use local for now.");
  return createLocalApi();
}

const Ctx = createContext<PheroApi | null>(null);

export function ApiProvider({ api, children }: { api: PheroApi; children: React.ReactNode }) {
  return <Ctx.Provider value={api}>{children}</Ctx.Provider>;
}

/** The data adapter for this run: LocalApi or HttpApi, behind the same PheroApi port. */
export function useApi(): PheroApi {
  const api = useContext(Ctx);
  if (!api) throw new Error("useApi must be used inside <ApiProvider>");
  return api;
}
