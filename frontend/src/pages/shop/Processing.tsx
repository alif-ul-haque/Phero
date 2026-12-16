import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { Check, TriangleAlert } from "lucide-react";
import { useApi } from "@/api";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { isAgentStep, stepKey } from "@/lib/agent";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { DropoffStatus } from "@/state/types";

interface Row {
  node: string;
  ok?: boolean; // undefined: not run yet
  summary?: string;
}

/** The drop-off agent at work, step by step, as the adapter reports it (FR-DROP-06): the server's
    live steps in api mode, the Round-1 steps replayed in local mode. Opens the result when done. */
export default function Processing() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const api = useApi();
  const { id = "" } = useParams();
  const [rows, setRows] = useState<Row[]>([]);
  const [final, setFinal] = useState<DropoffStatus | null>(null);

  useEffect(
    () =>
      api.dropoffs.watch(id, (e) => {
        if (e.type === "plan") setRows(e.nodes.map((node) => ({ node })));
        else if (e.type === "step")
          setRows((rs) =>
            rs.some((r) => r.node === e.node && r.ok === undefined)
              ? rs.map((r) => (r.node === e.node && r.ok === undefined ? { ...r, ok: e.ok, summary: e.summary } : r))
              : [...rs, { node: e.node, ok: e.ok, summary: e.summary }], // a branch step (retake, hold, block)
          );
        else if (e.type === "done") setFinal(e.status);
      }),
    [api, id],
  );

  useEffect(() => {
    if (!final) return;
    const timer = setTimeout(() => navigate(`/shop/dropoffs/${id}`, { replace: true }), 600);
    return () => clearTimeout(timer);
  }, [final, id, navigate]);

  const local = api.mode === "local";
  const label = (node: string) => (local ? t(`proc.${node}`) : isAgentStep(node) ? t(stepKey(node)) : node);
  const running = final ? -1 : rows.findIndex((r) => r.ok === undefined);

  return (
    <Page phone className="lg:max-w-[640px]">
      <PhoneFrame>
        <h1 className="mb-1 text-2xl font-bold">{t("proc.title")}</h1>
        <p className="text-muted-foreground">{t("proc.sub")}</p>
        <ol className="mt-2" aria-live="polite">
          {rows.map((r, i) => {
            const finished = r.ok !== undefined;
            const flagged = finished && !r.ok;
            const spinning = i === running;
            const sub = local ? t(`proc.${r.node}S`) : r.summary;
            return (
              <li
                key={`${r.node}-${i}`}
                data-step={r.node}
                data-state={flagged ? "flagged" : finished ? "done" : spinning ? "running" : "waiting"}
                className={cn("flex items-center gap-3 border-b py-2.5 last:border-b-0", finished || spinning ? "text-foreground" : "text-muted-foreground")}
              >
                <span
                  className={cn(
                    "grid size-[26px] shrink-0 place-items-center rounded-full border-2 bg-card text-[13px] font-bold [&_svg]:size-3.5",
                    finished && "border-primary bg-primary text-white",
                    flagged && "border-warning bg-warning",
                    spinning && "animate-spin border-primary border-t-transparent",
                  )}
                >
                  {flagged ? <TriangleAlert strokeWidth={3} /> : finished ? <Check strokeWidth={3} /> : spinning ? "" : digits(i + 1)}
                </span>
                <div>
                  <strong className="block leading-snug">{label(r.node)}</strong>
                  {sub && <small className="text-xs text-muted-foreground">{sub}</small>}
                </div>
              </li>
            );
          })}
        </ol>
      </PhoneFrame>
    </Page>
  );
}
