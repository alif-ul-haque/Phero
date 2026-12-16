import { Suspense, useEffect } from "react";
import { Link, Outlet, useLocation } from "react-router";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { DataErrorBoundary } from "@/components/DataError";

/** Page container. `phone` renders the narrow, phone-sized column used by the shop app. */
export function Page({ phone, className, children }: { phone?: boolean; className?: string; children: React.ReactNode }) {
  return <div className={cn("mx-auto px-4 pt-6 pb-4 sm:px-6", phone ? "max-w-[460px] lg:max-w-[1120px] lg:px-8 lg:pt-8" : "max-w-[1160px]", className)}>{children}</div>;
}

/** Phone-shaped card. */
export function PhoneFrame({ children }: { children: React.ReactNode }) {
  return <div className="rounded-[28px] border bg-card px-[18px] pt-5 pb-5 shadow-card">{children}</div>;
}

/** `en` keeps the English name on the English-only screens (brand and admin consoles, shared audit). */
export function Logo({ to = "/", label = true, en }: { to?: string; label?: boolean; en?: boolean }) {
  const { t } = useTranslation();
  return (
    <Link to={to} className="flex items-center gap-2 text-lg font-bold">
      <img src="/favicon.svg" alt="" className="size-7" />
      {label && <span>{en ? "Phero" : t("app.name")}</span>}
    </Link>
  );
}

export function LangToggle({ className }: { className?: string }) {
  const { t, i18n } = useTranslation();
  return (
    <button
      type="button"
      onClick={() => i18n.changeLanguage(i18n.language === "bn" ? "en" : "bn")}
      className={cn("rounded-full border bg-card px-3.5 py-1.5 text-sm hover:border-primary", className)}
    >
      {t("lang.switch")}
    </button>
  );
}

export function Footer({ en }: { en?: boolean }) {
  const { t } = useTranslation();
  return (
    <footer className="flex flex-wrap justify-between gap-2 px-6 pt-5 pb-7 text-xs text-muted-foreground print:hidden">
      <span>{en ? "© 2026 Phero · Team MIST_Dreamers" : t("app.foot")}</span>
      <span>{en ? "Dhaka, Bangladesh" : t("app.city")}</span>
    </footer>
  );
}

const Loading = () => <div className="p-10 text-center text-sm text-muted-foreground">…</div>;

/** Lazy-loaded route content, scrolled to the top on every navigation. */
export function RouteOutlet() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <DataErrorBoundary key={pathname}>
      <Suspense fallback={<Loading />}>
        <Outlet />
      </Suspense>
    </DataErrorBoundary>
  );
}
