import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Check, TriangleAlert, X } from "lucide-react";
import { api, type StepDone } from "@/api";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { MAIN_STEPS, stepKey } from "@/lib/agent";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";

const STOPS = ["mark_retake", "mark_held", "close_blocked", "close_rejected"];

/** The steps of the drop-off agent, as the server reports them. */
export default function Processing() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { id = "" } = useParams();
  const retake = useLocation().state === "retake";
  const [done, setDone] = useState<StepDone[]>([]);
  const [finished, setFinished] = useState(false);

  useEffect(() => {
    const stop = new AbortController();
    setDone([]);
    const leave = async () => {
      setFinished(true);
      await client.invalidateQueries();
      await new Promise((r) => setTimeout(r, 700)); // time to see the last tick
      if (!stop.signal.aborted) navigate(`/shop/dropoffs/${id}`, { replace: true });
    };
    // Without the live steps the result page still shows how it ended, so we go there in any case.
    api.follow(id, (step) => setDone((list) => [...list, step]), stop.signal).then(leave, () => (stop.signal.aborted ? undefined : leave()));
    return () => stop.abort();
  }, [id, client, navigate]);

  // After a retake the server first tells the old steps again. Only the steps since then count.
  const names = done.map((s) => s.step);
  const from = retake ? Math.max(names.lastIndexOf("mark_retake"), names.lastIndexOf("request_retake")) + 1 : 0;
  const results = new Map(done.slice(from).map((s) => [s.step, s]));
  const stopped = [...results.keys()].find((s) => STOPS.includes(s));
  const last = Math.max(-1, ...MAIN_STEPS.map((s, i) => (results.has(s) ? i : -1)));
  const steps = stopped ? [...MAIN_STEPS.slice(0, last + 1).filter((s) => results.has(s)), stopped] : MAIN_STEPS;
  const running = stopped || finished ? -1 : MAIN_STEPS.findIndex((s) => !results.has(s));

  return (
    <Page phone className="lg:max-w-[640px]">
      <PhoneFrame>
        <h1 className="mb-1 text-2xl font-bold">{t("proc.title")}</h1>
        <p className="text-muted-foreground">{t("proc.sub")}</p>
        <ol className="mt-2" data-testid="steps">
          {steps.map((s, i) => {
            const result = results.get(s);
            const flagged = s === stopped;
            return (
              <li key={s} className={cn("flex items-center gap-3 border-b py-2.5 last:border-b-0", result || i === running ? "text-foreground" : "text-muted-foreground")}>
                <span
                  className={cn(
                    "grid size-[26px] shrink-0 place-items-center rounded-full border-2 bg-card text-[13px] font-bold [&_svg]:size-3.5",
                    result && "border-primary bg-primary text-white",
                    result && (flagged || !result.ok) && "border-warning bg-warning",
                    i === running && "animate-spin border-primary border-t-transparent",
                  )}
                >
                  {!result ? i !== running && digits(i + 1) : flagged ? <TriangleAlert strokeWidth={3} /> : result.ok ? <Check strokeWidth={3} /> : <X strokeWidth={3} />}
                </span>
                <strong className="flex-1 leading-snug">{t(stepKey(s))}</strong>
                {result && api.mode === "api" && <small className="text-xs text-muted-foreground tabular-nums">{digits((result.ms / 1000).toFixed(2))} s</small>}
              </li>
            );
          })}
        </ol>
      </PhoneFrame>
    </Page>
  );
}
