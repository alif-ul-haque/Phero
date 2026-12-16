/* Picks the PheroApi adapter once at startup from VITE_DATA_MODE (D-010) and hands it to the
   screens through React context. Default: local, so the Vercel demo keeps working with no server. */
import { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createHttpApi } from "./http";
import { createLocalApi } from "./local";
import type { DataMode, PheroApi } from "./port";

export * from "./port";

export function dataMode(): DataMode {
  const mode = import.meta.env.VITE_DATA_MODE ?? "local";
  if (mode !== "local" && mode !== "api") throw new Error(`VITE_DATA_MODE must be "local" or "api", not "${mode}".`);
  return mode;
}

/** Fired when the backend refuses the stored token; AuthProvider then signs the user out. */
export const UNAUTHORIZED_EVENT = "phero:unauthorized";

/** The bearer token of the signed-in user (api mode), if it has not expired. */
function storedToken(): string | undefined {
  try {
    const s = JSON.parse(localStorage.getItem("phero.session") ?? "null") as { token?: string; expiresAt?: number } | null;
    if (s?.token && (!s.expiresAt || s.expiresAt > Date.now())) return s.token;
  } catch {
    /* no session */
  }
  return undefined;
}

export function createApi(mode: DataMode = dataMode()): PheroApi {
  if (mode === "api")
    return createHttpApi({
      baseUrl: import.meta.env.VITE_API_URL ?? "http://localhost:8000",
      getToken: storedToken,
      onUnauthorized: () => window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)),
    });
  return createLocalApi();
}

const Ctx = createContext<PheroApi | null>(null);

/** Gives the screens the adapter (useApi) and a TanStack Query cache. Any change the adapter
    reports (a save, or another tab in local mode) marks every cached answer as stale. */
export function ApiProvider({ api, children }: { api: PheroApi; children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: api.mode === "api" ? 1 : false, refetchOnWindowFocus: api.mode === "api", staleTime: 5_000 },
        },
      }),
  );
  useEffect(() => api.subscribe(() => void client.invalidateQueries()), [api, client]);
  return (
    <Ctx.Provider value={api}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </Ctx.Provider>
  );
}

/** The data adapter for this run: LocalApi or HttpApi, behind the same PheroApi port. */
export function useApi(): PheroApi {
  const api = useContext(Ctx);
  if (!api) throw new Error("useApi must be used inside <ApiProvider>");
  return api;
}
