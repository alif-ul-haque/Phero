import { Check } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card } from "@/components/ui/card";
import { useAuth } from "@/state/auth";

/** The pilot producer whose SKUs are already in the weighing table. */
export const PILOT_BRAND = "B-01";

export function useBrand() {
  const { session } = useAuth();
  return { id: session!.id, company: session!.name, hasData: session!.id === PILOT_BRAND };
}

/** A brand account with no SKUs onboarded yet. */
export function Onboarding({ company }: { company: string }) {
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
