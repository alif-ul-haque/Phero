import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import type { Dropoff } from "@/api";
import { q, startOfDay, useErrorText } from "@/api/hooks";
import { StatusTag } from "@/components/Ledger";
import { reasonKey } from "@/lib/agent";
import { fmt } from "@/lib/format";
import { dateTimeOf } from "@/lib/time";

const monthAgo = () => new Date(startOfDay().getTime() - 29 * 86_400_000);

/** What this collector brought before, so that the admin can tell a habit from a mistake (FR-DEC-03). */
export function CollectorHistory({ d }: { d: Dropoff }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const passport = useQuery(q.passport(d.collector.id));
  const recent = useQuery(q.dropoffs(monthAgo(), 500));
  const error = passport.error ?? recent.error;
  const p = passport.data;
  const others = recent.data?.filter((x) => x.collector.id === d.collector.id && x.id !== d.id).slice(0, 5);

  return (
    <section className="mt-4 rounded-xl border p-3.5 text-sm" data-testid="collector-history">
      <h3 className="mb-1.5 text-xs font-bold tracking-wide text-muted-foreground uppercase">History of {d.collector.name}</h3>
      {error ? (
        <p className="font-semibold text-danger">{errorText(error)}</p>
      ) : !p || !others ? (
        <p className="text-muted-foreground">…</p>
      ) : (
        <>
          <p>
            Registered {new Date(p.first_seen_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}.{" "}
            {p.total_dropoffs === 0 ? (
              `Nothing paid in the last ${p.days} days.`
            ) : (
              <>
                Paid in the last {p.days} days: <b>{fmt(p.total_dropoffs)} drop-offs</b>, {fmt(Number(p.total_verified_kg), 1)} kg, Tk {fmt(Number(p.total_income_bdt))}, at{" "}
                {fmt(p.shops_used.length)} {p.shops_used.length === 1 ? "shop" : "shops"}.
              </>
            )}
          </p>
          {others.length === 0 ? (
            <p className="mt-2 text-muted-foreground">No other drop-off in the last 30 days.</p>
          ) : (
            <ul className="mt-2">
              {others.map((x) => (
                <li key={x.id} className="flex items-start justify-between gap-3 border-t py-1.5">
                  <span className="min-w-0">
                    <b>{x.code}</b> · {x.shop.name} · {fmt(Number(x.typed_kg), 2)} kg
                    <small className="block text-muted-foreground">{[dateTimeOf(x.received_at), ...(x.reasons ?? []).map((r) => t(reasonKey(r)))].join(" · ")}</small>
                  </span>
                  <StatusTag status={x.status} />
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
