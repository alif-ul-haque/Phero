import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, ChartColumn, KeyRound, ShieldCheck, Store, UserRound, type LucideIcon } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { MatPhoto } from "@/components/art/MatPhoto";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";

interface RoleCard {
  key: "collector" | "shop" | "brand" | "admin";
  Icon: LucideIcon;
  cta?: { to: string; label: string; primary?: boolean }[];
}

const ROLES: RoleCard[] = [
  { key: "collector", Icon: UserRound },
  {
    key: "shop",
    Icon: Store,
    cta: [
      { to: "/signup", label: "w.signupShop", primary: true },
      { to: "/login?as=shopkeeper", label: "w.login" },
    ],
  },
  { key: "brand", Icon: ChartColumn, cta: [{ to: "/login?as=brand", label: "w.loginBrand" }] },
  { key: "admin", Icon: ShieldCheck, cta: [{ to: "/login?as=admin", label: "w.loginAdmin" }] },
];

export default function Welcome() {
  const { t } = useTranslation();
  const { digits, taka } = useFormat();

  return (
    <>
      <section className="border-b bg-gradient-to-b from-primary-soft/70 to-background">
        <Page className="grid items-center gap-8 pt-10 pb-12 lg:grid-cols-[1.1fr_1fr]">
          <div>
            <p className="text-xs font-semibold tracking-wide text-primary-dark uppercase">{t("w.eyebrow")}</p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-[2.6rem] sm:leading-[1.12]">{t("home.title")}</h1>
            <p className="mt-4 max-w-xl text-lg text-muted-foreground">{t("home.lead")}</p>
            <div className="mt-6 flex flex-wrap gap-2.5">
              <Link to="/signup" className={buttonVariants({ size: "lg" })}>
                {t("w.signupShop")} <ArrowRight />
              </Link>
              <Link to="/login" className={buttonVariants({ size: "lg", variant: "outline" })}>
                {t("w.login")}
              </Link>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[460px]">
            <div className="rounded-[26px] border bg-card p-3 shadow-card">
              <MatPhoto boxes className="block w-full overflow-hidden rounded-2xl" />
            </div>
            <div className="absolute -bottom-5 left-4 flex items-center gap-2.5 rounded-2xl bg-primary px-4 py-2.5 text-white shadow-lg">
              <span className="grid size-8 place-items-center rounded-full bg-white/20 text-lg">✓</span>
              <div>
                <b className="block leading-tight">{t("w.paidChip", { amount: taka(34) })}</b>
                <small className="text-xs opacity-90">{t("w.paidChipSub")}</small>
              </div>
            </div>
          </div>
        </Page>
      </section>

      <Page>
        <div className="grid gap-3 sm:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl border bg-card p-4">
              <b className="block text-2xl text-primary-dark">{t(`home.s${i}b`)}</b>
              <small className="text-sm text-muted-foreground">{t(`home.s${i}`)}</small>
            </div>
          ))}
        </div>

        <h2 className="mt-10 mb-3 text-xl font-bold">{t("home.flowTitle")}</h2>
        <ol className="grid grid-cols-2 gap-2.5 md:grid-cols-5">
          {[1, 2, 3, 4, 5].map((i) => (
            <li key={i} className="rounded-xl border bg-card p-3.5">
              <b className="block text-primary-dark">
                {digits(i)}. {t(`home.f${i}`)}
              </b>
              <small className="text-[13px] text-muted-foreground">{t(`home.f${i}s`)}</small>
            </li>
          ))}
        </ol>

        <h2 className="mt-10 mb-1 text-xl font-bold">{t("w.rolesTitle")}</h2>
        <p className="mb-4 text-muted-foreground">{t("w.rolesSub")}</p>
        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {ROLES.map(({ key, Icon, cta }) => (
            <Card key={key} className="flex flex-col">
              <span className="grid size-11 place-items-center rounded-xl bg-primary-soft text-primary">
                <Icon className="size-6" />
              </span>
              <h3 className="mt-3 text-lg font-bold">{t(`w.${key}`)}</h3>
              <p className="text-sm text-muted-foreground">{t(`w.${key}Who`)}</p>
              <p className="mt-3 flex items-start gap-1.5 rounded-lg bg-muted px-2.5 py-2 text-[13px]">
                <KeyRound className="mt-0.5 size-3.5 shrink-0 text-primary" /> {t(`w.${key}Login`)}
              </p>
              <p className="mt-3 flex-1 text-sm">{t(`w.${key}Do`)}</p>
              {cta && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {cta.map((c) => (
                    <Link key={c.to} to={c.to} className={cn(buttonVariants({ size: "sm", variant: c.primary ? "default" : "outline" }))}>
                      {t(c.label)}
                    </Link>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>

        <section className="mt-10 flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-primary px-6 py-6 text-white">
          <div>
            <h2 className="text-xl font-bold">{t("w.joinTitle")}</h2>
            <p className="opacity-90">{t("w.joinSub")}</p>
          </div>
          <Link to="/signup" className={buttonVariants({ variant: "outline", className: "border-white bg-white text-primary-dark" })}>
            {t("w.signupShop")} <ArrowRight />
          </Link>
        </section>
      </Page>
    </>
  );
}
