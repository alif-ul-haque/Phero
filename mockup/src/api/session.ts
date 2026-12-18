import type { Session } from "./port";

/* Who is signed in on this device. The HTTP adapter reads the token here. */

const KEY = "phero.session.v2";
const ENDED = "phero:session-ended";

export function readSession(): Session | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

export function writeSession(session: Session | null) {
  if (session) localStorage.setItem(KEY, JSON.stringify(session));
  else localStorage.removeItem(KEY);
}

/** The server no longer accepts the token: go back to the login page. */
export const endSession = () => window.dispatchEvent(new Event(ENDED));

export function onSessionEnded(done: () => void) {
  window.addEventListener(ENDED, done);
  return () => window.removeEventListener(ENDED, done);
}
