import { useParams } from "react-router";
import { Eye, ShieldX } from "lucide-react";
import { Footer, Logo, Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { LedgerExplorer } from "@/components/Ledger";
import { Card } from "@/components/ui/card";
import { DATA } from "@/data/sample";
import { fmt } from "@/lib/format";
import { totalCollected } from "@/lib/epr";
import { useStore } from "@/state/store";

/** Public, read-only audit view opened from a brand's share link. No login. */
export default function SharedAudit() {
  const { token } = useParams();
  const store = useStore();
  const link = store.shareLinks.find((l) => l.token === token);
  const brand = link && store.brands.find((b) => b.id === link.brandId);
  const valid = link && !link.revoked && brand;
  const entries = store.dropoffs.filter((d) => d.status !== "held");

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex items-center gap-3 border-b bg-white px-4 py-2.5 sm:px-6">
        <Logo en />
        <span className="flex-1" />
        <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-3 py-1 text-sm text-muted-foreground">
          <Eye className="size-4" /> Read-only audit view
        </span>
      </header>
      <main className="flex-1">
        {!valid ? (
          <Page className="max-w-[520px] pt-16">
            <Card className="text-center">
              <ShieldX className="mx-auto size-10 text-danger" />
              <h1 className="mt-3 text-xl font-bold">This link is not valid</h1>
              <p className="mt-1 text-muted-foreground">It may have been revoked by the brand. Ask them for a new link.</p>
            </Card>
          </Page>
        ) : (
          <Page>
            <PageHeader
              eyebrow={`Shared by ${brand.company}`}
              title="Collection evidence and ledger"
              sub={`EPR year ${DATA.company.year}: ${fmt(totalCollected(), 2)} t collected through ${DATA.company.evidence.shops} shops and ${fmt(DATA.company.evidence.dropoffs)} verified drop-offs. Open any batch to see its evidence, or re-check the hash chain.`}
            />
            <LedgerExplorer entries={entries} title="Batches" />
          </Page>
        )}
      </main>
      <Footer en />
    </div>
  );
}
