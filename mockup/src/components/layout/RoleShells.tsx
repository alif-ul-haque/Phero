import { NavLink, useNavigate } from "react-router";
import { I18nextProvider, useTranslation } from "react-i18next";
import { LogOut, type LucideIcon } from "lucide-react";
import { english } from "@/i18n";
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
      className="tap inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"
      title={label ?? t("w.logout")}
    >
      <LogOut className="size-4" />
      {!compact && (label ?? t("w.logout"))}
    </button>
  );
}

/** Shopkeeper app, bilingual. On a phone: top bar and a bottom tab bar.
    On a desktop (lg and up): a left sidebar with the same menu. */
export function ShopShell({ nav, title }: { nav: NavItem[]; title: string }) {
  const { t } = useTranslation();
  return (
    <div className="min-h-dvh pb-16 lg:flex lg:pb-0">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r bg-white lg:flex print:hidden" aria-label={t("snav.title")}>
        <div className="px-5 pt-5 pb-4">
          <Logo to="/shop" />
        </div>
        <div className="mx-3 mb-4 rounded-xl bg-primary-soft px-3.5 py-3">
          <small className="block text-xs font-semibold text-primary-dark">{t("w.shop")}</small>
          <b className="block truncate">{title}</b>
        </div>
        <nav className="flex flex-col gap-1 px-3">
          {nav.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-xl px-3.5 py-2.5 font-semibold text-muted-foreground hover:bg-muted hover:text-foreground",
                  isActive && "bg-primary text-white hover:bg-primary hover:text-white",
                )
              }
            >
              <Icon className="size-5" /> {t(label)}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto flex items-center justify-between gap-2 border-t px-4 py-3.5">
          <LangToggle className="px-3 py-1 text-[13px]" />
          <SignOut />
        </div>
      </aside>

      <div className="flex min-h-dvh min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-[1000] border-b bg-white/90 backdrop-blur lg:hidden print:hidden">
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
        <div className="hidden lg:block">
          <Footer />
        </div>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-[1000] border-t bg-white/95 backdrop-blur lg:hidden print:hidden" aria-label={t("snav.title")}>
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
    <I18nextProvider i18n={english}>
      <div className="flex min-h-dvh flex-col" lang="en">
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
    </I18nextProvider>
  );
}
