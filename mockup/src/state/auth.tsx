import { createContext, useContext, useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import type { Role, Session } from "@/api";
import { queryClient } from "@/api/hooks";
import { onSessionEnded, readSession, writeSession } from "@/api/session";

/* Who is signed in. Shopkeepers sign in with phone + OTP, brands and admins with email +
   password. Collectors never sign in. */

export const HOME: Record<Role, string> = { shopkeeper: "/shop", brand: "/brand", admin: "/admin" };

interface AuthCtx {
  session: Session | null;
  signIn: (s: Session) => void;
  signOut: () => void;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState(readSession);

  function change(next: Session | null) {
    writeSession(next);
    queryClient.clear(); // nobody sees what the last user loaded
    setSession(next);
  }
  useEffect(() => onSessionEnded(() => change(null)), []);

  return <Ctx.Provider value={{ session, signIn: change, signOut: () => change(null) }}>{children}</Ctx.Provider>;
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
