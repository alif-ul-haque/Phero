import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { Check, TriangleAlert } from "lucide-react";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useMyShop } from "./common";

// The drop-off agent graph, step by step
const STEPS = ["intake", "detect", "brands", "reconcile", "fraud", "pay", "ledger"] as const;
const FRAUD = STEPS.indexOf("fraud");
const TICK_MS = 430;

export default function Processing() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const { id } = useParams();
  const { dropoffs } = useMyShop();
  const rec = dropoffs.find((d) => d.id === id);
  const ok = rec?.status === "paid";
  const stopAt = ok ? STEPS.length : FRAUD + 1;
  const [done, setDone] = useState(0);

  useEffect(() => {
    if (!rec) return;
    if (done < stopAt) {
      const timer = setTimeout(() => setDone((d) => d + 1), TICK_MS);
      return () => clearTimeout(timer);
    }
    const timer = setTimeout(() => navigate(`/shop/dropoffs/${rec.id}`, { replace: true }), 600);
    return () => clearTimeout(timer);
  }, [done, stopAt, rec, navigate]);

  if (!rec) return <Navigate to="/shop" replace />;

  return (
    <Page phone className="lg:max-w-[640px]">
      <PhoneFrame>
        <h1 className="mb-1 text-2xl font-bold">{t("proc.title")}</h1>
        <p className="text-muted-foreground">{t("proc.sub")}</p>
        <ol className="mt-2">
          {STEPS.map((s, i) => {
            const finished = i < done;
            const running = i === done && done < stopAt;
            const flagged = finished && i === FRAUD && !ok;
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
