import { QueryClient, queryOptions, useMutation, useQueryClient, useSuspenseQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, ApiError, type DropoffStatus, type PassportDays } from ".";

/* What the pages ask for. Pages use `useSuspenseQuery`, so the page layout shows the
   "loading" and "something went wrong" screens, and a page only handles real data. */

export const queryClient = new QueryClient({
  defaultOptions: {
    // Without internet the library would wait for ever. But the server may run on this computer.
    mutations: { networkMode: "always" },
    queries: {
      networkMode: "always",
      staleTime: 2000,
      // A refusal of the server stays a refusal. Only a lost connection is worth a second try.
      retry: (failures, error) => failures < 2 && (!(error instanceof ApiError) || error.status === 0),
    },
  },
});

export const startOfDay = () => new Date(new Date().setHours(0, 0, 0, 0));
export const startOfMonth = () => new Date(new Date().getFullYear(), new Date().getMonth(), 1);

const OPEN: DropoffStatus[] = ["received", "processing", "approved"]; // the agent still works on it

export const q = {
  myShop: () => queryOptions({ queryKey: ["my-shop"], queryFn: () => api.myShop(), refetchInterval: 10_000 }),
  collectors: () => queryOptions({ queryKey: ["collectors"], queryFn: () => api.collectors() }),
  collector: (phone: string) => queryOptions({ queryKey: ["collector", phone], queryFn: () => api.findCollector(phone) }),
  passport: (id: string, days: PassportDays = 30) => queryOptions({ queryKey: ["passport", id, days], queryFn: () => api.passport(id, days) }),
  dropoffs: (since?: Date, limit?: number) =>
    queryOptions({ queryKey: ["dropoffs", since?.getTime(), limit], queryFn: () => api.dropoffs({ since, limit }), refetchInterval: 10_000 }),
  dropoff: (id: string) =>
    queryOptions({
      queryKey: ["dropoff", id],
      queryFn: () => api.dropoff(id),
      refetchInterval: ({ state }) => (state.data && OPEN.includes(state.data.status) ? 1500 : 10_000),
    }),

  overview: () => queryOptions({ queryKey: ["overview"], queryFn: () => api.overview(), refetchInterval: 5000 }),
  shops: () => queryOptions({ queryKey: ["shops"], queryFn: () => api.shops(), refetchInterval: 10_000 }),
  reviews: () => queryOptions({ queryKey: ["reviews"], queryFn: () => api.reviews(), refetchInterval: 5000 }),
  bins: () => queryOptions({ queryKey: ["bins"], queryFn: () => api.bins() }),
  routes: () => queryOptions({ queryKey: ["routes"], queryFn: () => api.routes() }),

  progress: () => queryOptions({ queryKey: ["progress"], queryFn: () => api.progress(), refetchInterval: 10_000 }),
  trend: () => queryOptions({ queryKey: ["trend"], queryFn: () => api.trend() }),
  partnerShops: () => queryOptions({ queryKey: ["partner-shops"], queryFn: () => api.partnerShops() }),
  skus: () => queryOptions({ queryKey: ["skus"], queryFn: () => api.skus() }),
  shareLinks: () => queryOptions({ queryKey: ["share-links"], queryFn: () => api.shareLinks() }),

  audit: (token: string) => queryOptions({ queryKey: ["audit", token], queryFn: () => api.audit(token) }),
  auditDropoff: (token: string, id: string) =>
    queryOptions({ queryKey: ["audit", token, id], queryFn: () => api.auditDropoff(token, id) }),
};

export const useMyShop = () => useSuspenseQuery(q.myShop()).data;

/** A change on the server. Everything on the screen is asked for again afterwards. */
export function useChange<In, Out>(change: (input: In) => Promise<Out>) {
  const client = useQueryClient();
  return useMutation({ mutationFn: change, onSuccess: () => client.invalidateQueries() });
}

/** The message for an error, in the language of the app. */
export function useErrorText() {
  const { t, i18n } = useTranslation();
  return (error: unknown) => {
    const key = `err.${error instanceof ApiError ? error.code : "INTERNAL_ERROR"}`;
    return i18n.exists(key) ? t(key) : t("err.INTERNAL_ERROR");
  };
}
