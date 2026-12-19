import { useState } from "react";
import { useSearchParams } from "react-router";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { api, type Dropoff } from "@/api";
import { q, startOfDay, useChange, useErrorText } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { CollectorHistory } from "@/components/CollectorHistory";
import { BatchDetail, BatchTable } from "@/components/Ledger";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fmt } from "@/lib/format";

// The API does not mark what a person decided, so this list holds what was decided since the page was opened.
const mine = new Set<string>();

function Decide({ d }: { d: Dropoff }) {
  const errorText = useErrorText();
  const [note, setNote] = useState("");
  const { mutate, isPending, error } = useChange(async (approve: boolean) => {
    await api.review(d.id, approve, note.trim());
    mine.add(d.id);
  });
  const ready = note.trim() !== "" && !isPending;
  return (
    <div className="mt-4 rounded-xl border border-amber-200 bg-warning-soft p-3.5" data-testid="decide">
      <p className="text-sm">
        Approving pays {d.collector.name} for the typed weight, <b>{fmt(Number(d.typed_kg), 2)} kg</b>. Rejecting pays nothing.
      </p>
      <Label htmlFor="note" className="mt-3">
        Your reason (kept with the decision)
      </Label>
      <Input id="note" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="For example: the scale photo shows less than the typed weight" className="h-10 text-sm" />
      {error && <p className="mt-2 text-sm font-semibold text-danger" role="alert">{errorText(error)}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button size="sm" disabled={!ready} onClick={() => mutate(true)}>
          <Check /> Approve and pay
        </Button>
        <Button size="sm" variant="danger" disabled={!ready} onClick={() => mutate(false)}>
          <X /> Reject
        </Button>
      </div>
    </div>
  );
}

const Chosen = ({ id }: { id: string }) => <BatchDetail b={useSuspenseQuery(q.dropoff(id)).data} />;

/** Human-in-the-loop: held drop-offs wait here; no money moves until an admin decides. */
export default function Review() {
  const { data: held } = useSuspenseQuery(q.reviews());
  const { data: today } = useSuspenseQuery(q.dropoffs(startOfDay()));
  const [params, setParams] = useSearchParams();
  const decided = today.filter((d) => d.status === "rejected" || (mine.has(d.id) && d.status !== "held"));
  const id = params.get("id") ?? held[0]?.id;
  const waiting = held.find((d) => d.id === id);
  const select = (x: string) => setParams({ id: x }, { replace: true });

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Review queue" sub="Drop-offs that the checks held back. A person decides; nothing is paid before that." />

      <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div className="space-y-3.5">
          <Card>
            <CardHeader>
              <CardTitle>Held ({held.length})</CardTitle>
              <CardDescription>Click a row to see why</CardDescription>
            </CardHeader>
            {held.length === 0 ? <p className="text-sm text-muted-foreground">The queue is empty.</p> : <BatchTable rows={held} selected={id} onSelect={select} />}
          </Card>
          {decided.length > 0 && (
            <Card>
              <CardTitle className="mb-2">Decided today</CardTitle>
              <BatchTable rows={decided} selected={id} onSelect={select} />
            </Card>
          )}
        </div>

        {waiting ? (
          <BatchDetail b={waiting}>
            <CollectorHistory d={waiting} />
            <Decide key={waiting.id} d={waiting} />
          </BatchDetail>
        ) : (
          id && <Chosen id={id} />
        )}
      </div>
    </Page>
  );
}
