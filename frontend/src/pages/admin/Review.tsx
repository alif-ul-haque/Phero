import { useSearchParams } from "react-router";
import { Check, X } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { BatchDetail, BatchTable } from "@/components/Ledger";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DATA } from "@/data/sample";
import { fmt } from "@/lib/format";
import { useStore } from "@/state/store";

/** Human-in-the-loop: held drop-offs wait here; no money moves until an admin decides. */
export default function Review() {
  const store = useStore();
  const [params, setParams] = useSearchParams();
  const held = store.dropoffs.filter((d) => d.status === "held");
  const decided = store.dropoffs.filter((d) => d.reason === "admin");
  const id = params.get("id");
  const current = store.dropoffs.find((d) => d.id === id) ?? held[0];

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Review queue" sub="Drop-offs held by the fraud agent. Approving pays the collector at the weight read from the scale photo." />

      <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div className="space-y-3.5">
          <Card>
            <CardHeader>
              <CardTitle>Held ({held.length})</CardTitle>
              <CardDescription>Oldest at the bottom</CardDescription>
            </CardHeader>
            {held.length === 0 ? (
              <p className="text-sm text-muted-foreground">The queue is empty.</p>
            ) : (
              <BatchTable rows={held} selected={current?.id} onSelect={(x) => setParams({ id: x })} />
            )}
          </Card>
          {decided.length > 0 && (
            <Card>
              <CardTitle className="mb-2">Decided by admin</CardTitle>
              <BatchTable rows={decided} selected={current?.id} onSelect={(x) => setParams({ id: x })} />
            </Card>
          )}
        </div>

        {current && (
          <BatchDetail b={current}>
            {current.status === "held" && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-warning-soft p-3.5">
                <p className="text-sm">
                  Typed <b>{fmt(current.kg, 2)} kg</b>, scale photo reads <b>{fmt(current.ocr, 2)} kg</b>. Approving pays{" "}
                  <b>Tk {Math.round(current.ocr * DATA.rates.pickerPerKg)}</b> to {current.collectorName} and credits the shop{" "}
                  <b>Tk {fmt(current.ocr * DATA.rates.shopPerKg, 2)}</b>.
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button size="sm" onClick={() => store.reviewDropoff(current.id, true)}>
                    <Check /> Approve at scale reading
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => store.reviewDropoff(current.id, false)}>
                    <X /> Reject
                  </Button>
                </div>
              </div>
            )}
          </BatchDetail>
        )}
      </div>
    </Page>
  );
}
