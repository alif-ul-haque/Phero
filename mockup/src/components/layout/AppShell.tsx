import { NavLink, Outlet, useLocation } from "react-router";
import { Suspense, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";

// Top-level screens shown in the navigation bar
export const NAV = [
  { to: "/", key: "nav.home", end: true },
  { to: "/shop", key: "nav.shop" },
  { to: "/passport", key: "nav.passport" },
  { to: "/brand", key: "nav.brand" },
  { to: "/report", key: "nav.report" },
  { to: "/audit", key: "nav.audit" },
] as const;

export function AppShell() {
  const { t, i18n } = useTranslation();
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-[1000] flex items-center gap-4 border-b bg-white/90 px-4 py-2.5 backdrop-blur print:hidden sm:px-6">
        <NavLink to="/" className="flex items-center gap-2 text-lg font-bold">
          <img src="/favicon.svg" alt="" className="size-7" />
          <span className="hidden sm:inline">Phero</span>
        </NavLink>
        <nav className="flex flex-1 gap-1 overflow-x-auto [scrollbar-width:none]" aria-label="Screens">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={"end" in n ? n.end : false}
              className={({ isActive }) =>
                cn(
                  "whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground",
                  isActive && "bg-primary-soft text-primary-dark",
                )
              }
            >
              {t(n.key)}
            </NavLink>
          ))}
        </nav>
        <button
          type="button"
          onClick={() => i18n.changeLanguage(i18n.language === "bn" ? "en" : "bn")}
          className="rounded-full border bg-card px-3.5 py-1.5 text-sm hover:border-primary"
        >
          {t("lang.switch")}
        </button>
      </header>

      <div className="border-b border-amber-200 bg-warning-soft px-3 py-1.5 text-center text-[13px] text-warning-foreground print:hidden">
        {t("banner")}
      </div>

      <main className="flex-1">
        <Suspense fallback={<div className="p-10 text-center text-sm text-muted-foreground">Loading…</div>}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="flex flex-wrap justify-between gap-2 px-6 pt-5 pb-7 text-xs text-muted-foreground print:hidden">
        <span>Team MIST_Dreamers · Aethermind 2026</span>
        <span>{t("foot")}</span>
      </footer>
    </div>
  );
}

/** Page container. `phone` renders the narrow, phone-sized column used by shop and picker screens. */
export function Page({ phone, className, children }: { phone?: boolean; className?: string; children: React.ReactNode }) {
  return <div className={cn("mx-auto px-4 pt-6 pb-2 sm:px-6", phone ? "max-w-[460px]" : "max-w-[1160px]", className)}>{children}</div>;
}

/** Phone-shaped card for the shop app and the Picker Passport. */
export function PhoneFrame({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-[28px] border bg-card px-[18px] pt-3 pb-5 shadow-card">
      <div className="mx-auto mb-4 h-[5px] w-16 rounded-full bg-slate-300/70" />
      {children}
    </div>
  );
}
