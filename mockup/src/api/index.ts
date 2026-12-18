import type { PheroApi } from "./port";

/* VITE_DATA_MODE=api|local picks the adapter (D-010). Without a setting the app uses the
   backend when VITE_API_URL is given, and otherwise stays in this browser. */

const { VITE_DATA_MODE, VITE_API_URL } = import.meta.env;
const local = VITE_DATA_MODE ? VITE_DATA_MODE === "local" : !VITE_API_URL;

export const api: PheroApi = local ? (await import("./local")).localApi : (await import("./http")).httpApi;
export * from "./port";
