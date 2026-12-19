import { ApiError } from "../port";
import { endSession, readSession } from "../session";

/* Small fetch wrapper: base URL, bearer token, and problem+json errors (RFC 9457). */

export const BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const ROOT = `${BASE}/api/v1`;

/** Photo links of the offline server come without a host name. */
export const absolute = (url: string) => (url.startsWith("/") ? BASE + url : url);

export interface Options {
  method?: "GET" | "POST" | "DELETE";
  json?: unknown;
  form?: FormData;
  query?: Record<string, string | number | undefined>;
  signal?: AbortSignal;
  /** Public pages and login do not send the token. */
  open?: boolean;
}

export async function send(path: string, { method = "GET", json, form, query, signal, open }: Options = {}): Promise<Response> {
  const url = new URL(ROOT + path);
  for (const [k, v] of Object.entries(query ?? {})) if (v !== undefined) url.searchParams.set(k, String(v));
  const headers: Record<string, string> = {};
  const token = open ? undefined : readSession()?.token;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (json !== undefined) headers["Content-Type"] = "application/json";

  let answer: Response;
  try {
    answer = await fetch(url, { method, headers, body: form ?? (json === undefined ? undefined : JSON.stringify(json)), signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError("NETWORK", 0, "The server could not be reached.");
  }
  if (answer.ok) return answer;
  throw refused(answer.status, await answer.json().catch(() => ({})), token);
}

function refused(status: number, problem: { code?: string; detail?: string }, token?: string) {
  if (status === 401 && token) endSession();
  return new ApiError(problem.code ?? "INTERNAL_ERROR", status, problem.detail ?? `HTTP ${status}`);
}

/** Sends photos and tells how much is sent, from 0 to 1. `fetch` cannot tell that, so this is an XMLHttpRequest. */
export const upload = <T>(path: string, form: FormData, onProgress?: (part: number) => void) =>
  new Promise<T>((done, fail) => {
    const token = readSession()?.token;
    const request = new XMLHttpRequest();
    request.open("POST", ROOT + path);
    if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);
    request.upload.onprogress = (e) => e.lengthComputable && onProgress?.(e.loaded / e.total);
    request.onerror = () => fail(new ApiError("NETWORK", 0, "The server could not be reached."));
    request.onload = () => {
      let answer;
      try {
        answer = JSON.parse(request.responseText);
      } catch {
        answer = {};
      }
      if (request.status >= 200 && request.status < 300) done(answer);
      else fail(refused(request.status, answer, token));
    };
    request.send(form);
  });

const WAIT = [1000, 3000];

/** Tries again when the connection is lost. Only for requests that the server may get twice. */
export async function again<T>(attempt: () => Promise<T>): Promise<T> {
  for (const ms of WAIT) {
    try {
      return await attempt();
    } catch (e) {
      if (!(e instanceof ApiError) || e.status !== 0) throw e;
      await new Promise((r) => setTimeout(r, ms));
    }
  }
  return attempt();
}

export const get = async <T>(path: string, options?: Options): Promise<T> => (await send(path, options)).json();
export const post = async <T>(path: string, options?: Options): Promise<T> => (await send(path, { ...options, method: "POST" })).json();

/** Reads a Server-Sent Events answer. EventSource cannot send our token, so we use fetch. */
export async function* events(path: string, signal: AbortSignal): AsyncGenerator<{ event: string; data: unknown }> {
  const answer = await send(path, { signal });
  const reader = answer.body!.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const blocks = (rest + value).split("\n\n");
    rest = blocks.pop()!;
    for (const block of blocks) {
      const field = (name: string) => block.split("\n").find((l) => l.startsWith(`${name}: `))?.slice(name.length + 2);
      const data = field("data");
      if (data) yield { event: field("event") ?? "message", data: JSON.parse(data) };
    }
  }
}
