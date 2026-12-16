import { Suspense } from "react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { useApi } from "@/api";
import { EvidenceDetail } from "@/components/Evidence";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { BatchDetail, LedgerExplorer } from "@/components/Ledger";
import type { DropoffRec } from "@/state/types";

/** api mode: the list carries no evidence, so the selected batch is loaded on its own. */
function ApiBatch({ b }: { b: DropoffRec }) {
  const api = useApi();
  const rec = useSuspenseQuery({ queryKey: ["dropoff", b.id], queryFn: async () => (await api.dropoffs.get(b.id)) ?? null }).data ?? b;
  return rec.evidence ? <EvidenceDetail b={rec} ev={rec.evidence} /> : <BatchDetail b={rec} />;
}

export default function Ledger() {
  const api = useApi();
  const dropoffs = useSuspenseQuery({ queryKey: ["dropoffs"], queryFn: () => api.dropoffs.list() }).data;
  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Ledger" sub="Every drop-off, paid, held or rejected, is an append-only entry chained to the one before it." />
      <LedgerExplorer
        entries={dropoffs}
        verify={() => api.ledger.verify()}
        detail={
          api.mode === "local"
            ? undefined
            : (b) => (
                <Suspense key={b.id} fallback={null}>
                  <ApiBatch b={b} />
                </Suspense>
              )
        }
      />
    </Page>
  );
}
