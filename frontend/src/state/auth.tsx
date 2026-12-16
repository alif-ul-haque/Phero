import { createContext, useContext, useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import { UNAUTHORIZED_EVENT } from "@/api";
import type { Role, Session } from "./types";

/* Who is signed in. Shopkeepers sign in with phone + OTP, brands and admins with email +
   password. Collectors never sign in. The session is kept on this device only. */

const KEY = "phero.session";

export const HOME: Record<Role, string> = { shopkeeper: "/shop", brand: "/brand", admin: "/admin" };

interface AuthCtx {
  session: Session | null;
  signIn: (s: Session) => void;
  signOut: () => void;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => {
    try {
      const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Session | null;
      return s?.expiresAt && s.expiresAt < Date.now() ? null : s; // an expired api-mode token means signed out
    } catch {
      return null;
    }
  });

  useEffect(() => {
    if (session) localStorage.setItem(KEY, JSON.stringify(session));
    else localStorage.removeItem(KEY);
  }, [session]);

  // api mode: the server refused the token (expired or revoked), so sign out; RequireRole then opens the login page
  useEffect(() => {
    const out = () => setSession(null);
    window.addEventListener(UNAUTHORIZED_EVENT, out);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, out);
  }, []);

  return <Ctx.Provider value={{ session, signIn: setSession, signOut: () => setSession(null) }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Route guard: only the given role may enter; others go to their own home or to the login page. */
export function RequireRole({ role }: { role: Role }) {
  const { session } = useAuth();
  const { pathname } = useLocation();
  if (!session) return <Navigate to={`/login?as=${role}&next=${encodeURIComponent(pathname)}`} replace />;
  if (session.role !== role) return <Navigate to={HOME[session.role]} replace />;
  return <Outlet />;
}
