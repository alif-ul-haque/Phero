import { NavLink, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { LogOut, type LucideIcon } from "lucide-react";
import { useAuth } from "@/state/auth";
import { cn } from "@/lib/utils";
import { Footer, LangToggle, Logo, RouteOutlet } from "./Page";

export interface NavItem {
  to: string;
  label: string; // i18n key in the shop app, plain text in the consoles
  Icon: LucideIcon;
  end?: boolean;
}

function SignOut({ compact, label }: { compact?: boolean; label?: string }) {
  const { t } = useTranslation();
  const { signOut } = useAuth();
  const navigate = useNavigate();
  return (
    <button
      type="button"
      onClick={() => {
        signOut();
        navigate("/");
      }}
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"
      title={label ?? t("w.logout")}
    >
      <LogOut className="size-4" />
      {!compact && (label ?? t("w.logout"))}
    </button>
  );
}

/** Shopkeeper app: phone layout, bilingual, with a bottom tab bar. */
export function ShopShell({ nav, title }: { nav: NavItem[]; title: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-dvh flex-col pb-16">
      <header className="sticky top-0 z-[1000] border-b bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-[460px] items-center gap-2.5 px-4 py-2.5">
          <Logo to="/shop" label={false} />
          <b className="min-w-0 flex-1 truncate">{title}</b>
          <LangToggle className="px-3 py-1 text-[13px]" />
          <SignOut compact />
        </div>
      </header>
      <main className="flex-1">
        <RouteOutlet />
      </main>
      <nav className="fixed inset-x-0 bottom-0 z-[1000] border-t bg-white/95 backdrop-blur" aria-label="Shop app">
        <div className="mx-auto grid max-w-[460px]" style={{ gridTemplateColumns: `repeat(${nav.length}, 1fr)` }}>
          {nav.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn("flex flex-col items-center gap-0.5 py-2 text-[11px] font-semibold text-muted-foreground", isActive && "text-primary")
              }
            >
              <Icon className="size-5" />
              {t(label)}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}

/** Brand and admin consoles: wide layout, English (B2B). */
export function ConsoleShell({ nav, who, badge }: { nav: NavItem[]; who: string; badge: string }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-[1000] border-b bg-white/90 backdrop-blur print:hidden">
        <div className="flex items-center gap-4 px-4 py-2.5 sm:px-6">
          <Logo to={nav[0].to} en />
          <span className="hidden rounded-full bg-primary-soft px-2.5 py-0.5 text-xs font-semibold text-primary-dark sm:inline">{badge}</span>
          <nav className="flex flex-1 gap-1 overflow-x-auto [scrollbar-width:none]">
            {nav.map(({ to, label, Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground",
                    isActive && "bg-primary-soft text-primary-dark",
                  )
                }
              >
                <Icon className="size-4" /> {label}
              </NavLink>
            ))}
          </nav>
          <span className="hidden text-sm text-muted-foreground lg:inline">{who}</span>
          <SignOut label="Log out" />
        </div>
      </header>
      <main className="flex-1">
        <RouteOutlet />
      </main>
      <Footer en />
    </div>
  );
}
