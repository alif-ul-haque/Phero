import { useSuspenseQueries, useSuspenseQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import type { EprCategory, SkuRow } from "@/api";
import { q } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card } from "@/components/ui/card";

export const PACKS: Record<SkuRow["pack_type"], string> = {
  mono_film: "Film",
  multilayer: "Multilayer",
  pet: "PET",
  rigid_other: "Hard plastic",
  other: "Other",
};

const DESTINATIONS: Record<SkuRow["destination_kind"], string> = { recycler: "Recycling", energy_recovery: "Energy recovery" };

const ORDER: EprCategory[] = ["flexible", "rigid", "single_use", "eps", "other"];

/** Everything the dashboard and the report show about this brand. */
export function useBrandData() {
  const [{ data: progress }, { data: shops }, { data: skus }] = useSuspenseQueries({ queries: [q.progress(), q.partnerShops(), q.skus()] });
  const sum = (list: { collected_kg: string }[]) => list.reduce((s, x) => s + Number(x.collected_kg), 0);
  const routes = new Map<string, number>();
  for (const s of skus) routes.set(DESTINATIONS[s.destination_kind], (routes.get(DESTINATIONS[s.destination_kind]) ?? 0) + Number(s.kg));
  return {
    company: progress.company_name,
    year: progress.epr_year,
    updated: new Date(progress.updated_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }),
    categories: progress.categories
      .filter((c) => Number(c.placed_on_market_kg) > 0 || Number(c.collected_kg) > 0)
      .sort((a, b) => ORDER.indexOf(a.category) - ORDER.indexOf(b.category)),
    unattributed: Number(progress.unattributed_kg),
    thanas: progress.thanas.map((t) => ({ ...t, shops: shops.filter((s) => s.thana === t.thana).length })),
    total: sum(progress.categories),
    dropoffs: progress.thanas.reduce((s, t) => s + t.dropoffs_count, 0),
    shops,
    skus: [...skus].sort((a, b) => Number(b.kg) - Number(a.kg)),
    routes: [...routes],
  };
}

/** The data of the brand, or the first steps for a new account. */
export function BrandPage({ children }: { children: React.ReactNode }) {
  const { data } = useSuspenseQuery(q.progress());
  const empty = data.categories.every((c) => Number(c.placed_on_market_kg) === 0 && Number(c.collected_kg) === 0);
  return empty ? <Onboarding company={data.company_name} /> : children;
}

/** A brand account with no SKUs onboarded yet. */
function Onboarding({ company }: { company: string }) {
  const steps = [
    ["Account created by the Phero team", true],
    ["Send your SKU list with pack type and unit weight (g)", false],
    ["Enter placed-on-market tonnage per EPR category for this year", false],
    ["Your collected kg appear here as shops record drop-offs", false],
  ] as const;
  return (
    <Page className="max-w-[760px]">
      <PageHeader eyebrow="Brand / PRO" title={company} sub="Your dashboard fills in once your SKUs are on the Phero weighing table." />
      <Card>
        <ol className="space-y-3">
          {steps.map(([text, done], i) => (
            <li key={text} className="flex items-center gap-3">
              <span
                className={
                  done
                    ? "grid size-7 place-items-center rounded-full bg-primary text-white"
                    : "grid size-7 place-items-center rounded-full border-2 text-xs font-bold text-muted-foreground"
                }
              >
                {done ? <Check className="size-4" strokeWidth={3} /> : i + 1}
              </span>
              <span className={done ? "" : "text-muted-foreground"}>{text}</span>
            </li>
          ))}
        </ol>
      </Card>
    </Page>
  );
}
