import { useSuspenseQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { q } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { LedgerExplorer } from "@/components/Ledger";

export default function Ledger() {
  const { data } = useSuspenseQuery(q.dropoffs());
  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Ledger" sub="Every drop-off, paid, held or blocked, is written to an append-only ledger and chained to the entry before it. These are the latest 100." />
      <LedgerExplorer rows={data} load={q.dropoff} verify={() => api.verifyLedger()} />
    </Page>
  );
}
