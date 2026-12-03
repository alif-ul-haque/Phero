import { useEffect, useState } from "react";
import { Navigate, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Check, TriangleAlert } from "lucide-react";
import { Page, PhoneFrame } from "@/components/layout/AppShell";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useDropoff } from "@/state/dropoff";
import { ShopHeader } from "./ShopHeader";

// The drop-off agent graph, shown as a timed animation in the mockup
const STEPS = ["intake", "detect", "brands", "reconcile", "fraud", "pay", "ledger"] as const;
const FRAUD = STEPS.indexOf("fraud");
const TICK_MS = 430;

export default function Processing() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const { draft, outcome } = useDropoff();
  const [done, setDone] = useState(0); // number of finished steps
  const stopAt = outcome === "paid" ? STEPS.length : FRAUD + 1;

  useEffect(() => {
    if (done < stopAt) {
      const id = setTimeout(() => setDone((d) => d + 1), TICK_MS);
      return () => clearTimeout(id);
    }
    const id = setTimeout(() => navigate(outcome === "paid" ? "/shop/result" : `/shop/${outcome}`, { replace: true }), 600);
    return () => clearTimeout(id);
  }, [done, stopAt, outcome, navigate]);

  if (!draft.mat) return <Navigate to="/shop" replace />;

  return (
    <Page phone>
      <PhoneFrame>
        <ShopHeader />
        <h1 className="mt-3.5 mb-1 text-2xl font-bold">{t("proc.title")}</h1>
        <p className="text-muted-foreground">{t("proc.sub")}</p>
        <ol className="mt-2">
          {STEPS.map((s, i) => {
            const finished = i < done;
            const running = i === done && done < stopAt;
            const flagged = finished && i === FRAUD && outcome !== "paid";
            return (
              <li key={s} className={cn("flex items-center gap-3 border-b py-2.5 last:border-b-0", finished || running ? "text-foreground" : "text-muted-foreground")}>
                <span
                  className={cn(
                    "grid size-[26px] shrink-0 place-items-center rounded-full border-2 bg-card text-[13px] font-bold [&_svg]:size-3.5",
                    finished && "border-primary bg-primary text-white",
                    flagged && "border-warning bg-warning",
                    running && "animate-spin border-primary border-t-transparent",
                  )}
                >
                  {flagged ? <TriangleAlert strokeWidth={3} /> : finished ? <Check strokeWidth={3} /> : running ? "" : digits(i + 1)}
                </span>
                <div>
                  <strong className="block leading-snug">{t(`proc.${s}`)}</strong>
                  <small className="text-xs text-muted-foreground">{t(`proc.${s}S`)}</small>
                </div>
              </li>
            );
          })}
        </ol>
      </PhoneFrame>
    </Page>
  );
}
