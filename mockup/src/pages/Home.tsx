import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, ChartColumn, FileText, IdCard, ScanSearch, Store } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { NAV, Page } from "@/components/layout/AppShell";
import { useFormat } from "@/lib/format";

const ROLES = [
  { to: "/shop", key: "shop", Icon: Store },
  { to: "/passport", key: "passport", Icon: IdCard },
  { to: "/brand", key: "brand", Icon: ChartColumn },
  { to: "/report", key: "report", Icon: FileText },
  { to: "/audit", key: "audit", Icon: ScanSearch },
];

const ARCH_URL = "https://github.com/alif-ul-haque/Phero/blob/main/docs/architecture.svg";

export default function Home() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const roles = ROLES.filter((r) => NAV.some((n) => n.to === r.to));

  return (
    <Page>
      <section className="grid items-center gap-7 py-4 lg:grid-cols-[1.15fr_1fr]">
        <div>
          <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{t("home.eyebrow")}</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-[2.5rem] sm:leading-[1.15]">{t("home.title")}</h1>
          <p className="mt-3 max-w-xl text-lg text-muted-foreground">{t("home.lead")}</p>
          <div className="mt-5 flex flex-wrap gap-2.5">
            {roles.length > 0 && (
              <Link to="/shop" className={buttonVariants()}>
                {t("home.ctaShop")} <ArrowRight />
              </Link>
            )}
            <a href={ARCH_URL} target="_blank" rel="noopener" className={buttonVariants({ variant: "outline" })}>
              {t("home.ctaArch")}
            </a>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-2.5">
          {[1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl border bg-card p-3.5">
              <b className="block text-2xl text-primary-dark">{t(`home.s${i}b`)}</b>
              <small className="text-xs text-muted-foreground">{t(`home.s${i}`)}</small>
            </div>
          ))}
        </div>
      </section>

      <h2 className="mt-7 mb-3 text-lg font-bold">{t("home.flowTitle")}</h2>
      <div className="grid grid-cols-2 gap-2.5 md:grid-cols-5">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="rounded-xl border bg-card p-3">
            <b className="block text-primary-dark">
              {digits(i)}. {t(`home.f${i}`)}
            </b>
            <small className="text-[13px] text-muted-foreground">{t(`home.f${i}s`)}</small>
          </div>
        ))}
      </div>

      {roles.length > 0 && (
        <>
          <h2 className="mt-7 mb-3 text-lg font-bold">{t("home.rolesTitle")}</h2>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-3.5">
            {roles.map(({ to, key, Icon }) => (
              <Link key={to} to={to}>
                <Card className="h-full transition hover:-translate-y-0.5 hover:border-primary">
                  <Icon className="size-7 text-primary" />
                  <h3 className="mt-2 mb-1 font-bold">{t(`role.${key}`)}</h3>
                  <p className="text-sm text-muted-foreground">{t(`role.${key}P`)}</p>
                </Card>
              </Link>
            ))}
          </div>
        </>
      )}
    </Page>
  );
}
