import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { buttonVariants } from "@/components/ui/button";
import { HOME, useAuth } from "@/state/auth";
import { Footer, LangToggle, Logo, RouteOutlet } from "./Page";

/** Header for visitors: welcome, login and sign-up pages. */
export function PublicShell() {
  const { t } = useTranslation();
  const { session } = useAuth();
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-[1000] flex items-center gap-3 border-b bg-white/90 px-4 py-2.5 backdrop-blur sm:px-6">
        <Logo />
        <span className="flex-1" />
        <LangToggle />
        {session ? (
          <Link to={HOME[session.role]} className={buttonVariants({ size: "sm" })}>
            {t("w.dashboard")}
          </Link>
        ) : (
          <>
            <Link to="/login" className={buttonVariants({ size: "sm", variant: "ghost" })}>
              {t("w.login")}
            </Link>
            <Link to="/signup" className={buttonVariants({ size: "sm" })}>
              {t("w.signup")}
            </Link>
          </>
        )}
      </header>
      <main className="flex-1">
        <RouteOutlet />
      </main>
      <Footer />
    </div>
  );
}
