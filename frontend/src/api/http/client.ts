/* A small fetch wrapper for the FastAPI backend: base URL + /api/v1, the bearer token, JSON or
   multipart bodies, and RFC 9457 problem+json errors turned into ApiError with the backend's code. */
import { ApiError } from "../port";
import type { ProblemDetail } from "./dto";

export interface HttpClientOptions {
  /** e.g. http://localhost:8000 (no trailing /api/v1) */
  baseUrl: string;
  /** The current bearer token, if signed in. */
  getToken: () => string | undefined;
  /** Called when the server says the token is no longer valid (401 on a signed-in request). */
  onUnauthorized?: () => void;
}

type Query = Record<string, string | number | boolean | undefined | null>;

export interface RequestOptions {
  query?: Query;
  json?: unknown;
  form?: FormData;
  /** Use this token instead of the stored one (right after sign-in, before the session is saved). */
  token?: string;
  signal?: AbortSignal;
}

const CODE_BY_STATUS: Record<number, string> = {
  401: "UNAUTHORIZED",
  403: "FORBIDDEN",
  404: "NOT_FOUND",
  409: "CONFLICT",
  413: "PAYLOAD_TOO_LARGE",
  422: "VALIDATION_ERROR",
  503: "SERVICE_NOT_READY",
};

export function createHttpClient(opts: HttpClientOptions) {
  const root = `${opts.baseUrl.replace(/\/+$/, "")}/api/v1`;

  async function request<T>(method: string, path: string, o: RequestOptions = {}): Promise<T> {
    const url = new URL(root + path);
    for (const [k, v] of Object.entries(o.query ?? {})) if (v !== undefined && v !== null) url.searchParams.set(k, String(v));

    const token = o.token ?? opts.getToken();
    const headers: Record<string, string> = { Accept: "application/json, application/problem+json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    let body: BodyInit | undefined;
    if (o.form) body = o.form;
    else if (o.json !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(o.json);
    }

    let res: Response;
    try {
      res = await fetch(url, { method, headers, body, signal: o.signal });
    } catch (e) {
      if ((e as Error).name === "AbortError") throw e;
      throw new ApiError("NETWORK_ERROR", "Cannot reach the Phero server. Check the internet connection.", 0);
    }

    if (!res.ok) {
      let problem: Partial<ProblemDetail> = {};
      try {
        problem = (await res.json()) as ProblemDetail;
      } catch {
        /* not JSON */
      }
      if (res.status === 401 && token) opts.onUnauthorized?.();
      throw new ApiError(problem.code ?? CODE_BY_STATUS[res.status] ?? `HTTP_${res.status}`, problem.detail ?? res.statusText, res.status);
    }
    if (res.status === 204) return undefined as T;
    const type = res.headers.get("content-type") ?? "";
    if (type.includes("json")) return (await res.json()) as T;
    return (await res.blob()) as T;
  }

  return {
    root,
    request,
    get: <T>(path: string, o?: RequestOptions) => request<T>("GET", path, o),
    post: <T>(path: string, o?: RequestOptions) => request<T>("POST", path, o),
    del: <T>(path: string, o?: RequestOptions) => request<T>("DELETE", path, o),
  };
}

export type HttpClient = ReturnType<typeof createHttpClient>;
