import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { LedgerExplorer } from "@/components/Ledger";
import { useStore } from "@/state/store";

export default function Ledger() {
  const { dropoffs } = useStore();
  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Ledger" sub="Every drop-off, paid, held or rejected, is an append-only entry chained to the one before it." />
      <LedgerExplorer entries={dropoffs} />
    </Page>
  );
}
