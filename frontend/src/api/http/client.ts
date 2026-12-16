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

  /** POST a multipart form with upload progress (XHR: fetch cannot report upload progress). A
      request that never reached the server is retried after 1 s and 3 s; the form's idempotency
      key makes a repeat safe. */
  async function upload<T>(path: string, form: FormData, onProgress?: (fraction: number) => void): Promise<T> {
    const attempt = () =>
      new Promise<T>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", root + path);
        const token = opts.getToken();
        if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
        xhr.setRequestHeader("Accept", "application/json, application/problem+json");
        xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(e.loaded / e.total);
        xhr.onload = () => {
          let body: (Partial<ProblemDetail> & Record<string, unknown>) | undefined;
          try {
            body = JSON.parse(xhr.responseText);
          } catch {
            /* not JSON */
          }
          if (xhr.status >= 200 && xhr.status < 300) return resolve(body as T);
          if (xhr.status === 401 && token) opts.onUnauthorized?.();
          reject(new ApiError(body?.code ?? CODE_BY_STATUS[xhr.status] ?? `HTTP_${xhr.status}`, body?.detail ?? xhr.statusText, xhr.status));
        };
        xhr.onerror = () => reject(new ApiError("NETWORK_ERROR", "Cannot reach the Phero server. Check the internet connection.", 0));
        xhr.send(form);
      });
    for (let i = 0; ; i++) {
      try {
        return await attempt();
      } catch (e) {
        if (!(e instanceof ApiError) || e.code !== "NETWORK_ERROR" || i >= 2) throw e;
        await new Promise((r) => setTimeout(r, [1000, 3000][i]));
      }
    }
  }

  /** Open a streaming GET (Server-Sent Events) with the bearer token, which EventSource cannot send. */
  async function open(path: string, signal: AbortSignal): Promise<Response> {
    const token = opts.getToken();
    const res = await fetch(root + path, { headers: { Accept: "text/event-stream", ...(token ? { Authorization: `Bearer ${token}` } : {}) }, signal });
    if (!res.ok || !res.body) throw new ApiError(CODE_BY_STATUS[res.status] ?? `HTTP_${res.status}`, res.statusText, res.status);
    return res;
  }

  return {
    root,
    request,
    upload,
    open,
    get: <T>(path: string, o?: RequestOptions) => request<T>("GET", path, o),
    post: <T>(path: string, o?: RequestOptions) => request<T>("POST", path, o),
    del: <T>(path: string, o?: RequestOptions) => request<T>("DELETE", path, o),
  };
}

export type HttpClient = ReturnType<typeof createHttpClient>;
