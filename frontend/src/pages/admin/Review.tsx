import { useState } from "react";
import { useSearchParams } from "react-router";
import { useTranslation } from "react-i18next";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { EvidenceDetail } from "@/components/Evidence";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { BatchDetail, BatchTable } from "@/components/Ledger";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { DATA } from "@/data/sample";
import { fmt } from "@/lib/format";
import type { DropoffRec } from "@/state/types";

/** Approve or reject one held drop-off, with the note the audit trail keeps. */
function Decision({ rec, onDone }: { rec: DropoffRec; onDone: (approved: boolean) => void }) {
  const { t } = useTranslation();
  const api = useApi();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function decide(decision: "approve" | "reject") {
    if (!note.trim()) return setError(t("adm.noteNeeded"));
    setBusy(true);
    setError("");
    try {
      await api.reviews.decide(rec.id, decision, note);
      onDone(decision === "approve");
    } catch (e) {
      setError(errorText(t, e));
      setBusy(false);
    }
  }

  return (
    <div className="mt-4 rounded-xl border border-amber-200 bg-warning-soft p-3.5">
      {api.mode === "local" ? (
        <p className="text-sm">
          Typed <b>{fmt(rec.kg, 2)} kg</b>, scale photo reads <b>{fmt(rec.ocr, 2)} kg</b>. Approving pays{" "}
          <b>Tk {Math.round(rec.ocr * DATA.rates.pickerPerKg)}</b> to {rec.collectorName} and credits the shop <b>Tk {fmt(rec.ocr * DATA.rates.shopPerKg, 2)}</b>.
        </p>
      ) : (
        <p className="text-sm">{t("adm.decideSub", { name: rec.collectorName })}</p>
      )}
      <Label htmlFor="review-note" className="mt-3 mb-1 block text-sm font-semibold">
        {t("adm.note")}
      </Label>
      <textarea
        id="review-note"
        value={note}
        maxLength={500}
        rows={2}
        onChange={(e) => setNote(e.target.value)}
        placeholder={t("adm.notePh")}
        className="w-full rounded-lg border bg-card px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-primary"
      />
      {error && (
        <p role="alert" className="mt-1.5 text-sm font-semibold text-danger">
          {error}
        </p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button size="sm" disabled={busy} onClick={() => decide("approve")}>
          <Check /> {api.mode === "local" ? "Approve at scale reading" : t("adm.approve")}
        </Button>
        <Button size="sm" variant="danger" disabled={busy} onClick={() => decide("reject")}>
          <X /> {t("adm.reject")}
        </Button>
      </div>
    </div>
  );
}

/** Human-in-the-loop: held drop-offs wait here; no money moves until an admin decides (FR-DEC-03). */
export default function Review() {
  const { t } = useTranslation();
  const api = useApi();
  const [params, setParams] = useSearchParams();
  const [last, setLast] = useState<{ id: string; approved: boolean } | null>(null);
  const held = useSuspenseQuery({ queryKey: ["reviews"], queryFn: () => api.reviews.queue() }).data;
  // Round-1 store: decisions stay visible below the queue (the API has no list of past decisions)
  const all = useSuspenseQuery({ queryKey: ["dropoffs", "decided"], queryFn: () => (api.mode === "local" ? api.dropoffs.list() : Promise.resolve([])) }).data;
  const decided = all.filter((d) => d.reason === "admin");
  const id = params.get("id");
  const current = held.find((d) => d.id === id) ?? decided.find((d) => d.id === id) ?? held[0];
  const done = (rec: DropoffRec) => (approved: boolean) => setLast({ id: rec.code ?? rec.id, approved });

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Review queue" sub="Drop-offs held by the fraud agent. Approving pays the collector at the weight read from the scale photo." />

      {last && (
        <p role="status" className="mb-3.5 rounded-xl bg-primary-soft px-3.5 py-2.5 text-sm font-semibold text-primary-dark">
          {t(last.approved ? "adm.decidedOk" : "adm.decidedNo", { id: last.id })}
        </p>
      )}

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

        {current &&
          (current.evidence ? (
            <EvidenceDetail key={current.id} b={current} ev={current.evidence}>
              {current.status === "held" && <Decision rec={current} onDone={done(current)} />}
            </EvidenceDetail>
          ) : (
            <BatchDetail key={current.id} b={current}>
              {current.status === "held" && <Decision rec={current} onDone={done(current)} />}
            </BatchDetail>
          ))}
      </div>
    </Page>
  );
}
