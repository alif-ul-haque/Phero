import { Suspense } from "react";
import { useParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { Eye, ShieldX } from "lucide-react";
import { api, ApiError } from "@/api";
import { q, useErrorText } from "@/api/hooks";
import { Footer, Logo, Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { LedgerExplorer } from "@/components/Ledger";
import { Card } from "@/components/ui/card";
import { weight } from "@/lib/format";
import { yearName } from "@/lib/plastic";

/** Public, read-only audit view opened from a brand's share link. No login. */
export default function SharedAudit() {
  const { token = "" } = useParams();
  const errorText = useErrorText();
  const { data, error } = useQuery(q.audit(token));
  const collected = data?.categories.reduce((s, c) => s + Number(c.collected_kg), 0) ?? 0;

  return (
    <div className="flex min-h-dvh flex-col" lang="en">
      <header className="flex items-center gap-3 border-b bg-white px-4 py-2.5 sm:px-6">
        <Logo en />
        <span className="flex-1" />
        <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-3 py-1 text-sm text-muted-foreground">
          <Eye className="size-4" /> Read-only audit view
        </span>
      </header>
      <main className="flex-1">
        {error && (
          <Page className="max-w-[520px] pt-16">
            <Card className="text-center">
              <ShieldX className="mx-auto size-10 text-danger" />
              <h1 className="mt-3 text-xl font-bold">{error instanceof ApiError && error.status === 0 ? errorText(error) : "This link is not valid"}</h1>
              <p className="mt-1 text-muted-foreground">It may have expired, or the brand revoked it. Ask them for a new link.</p>
            </Card>
          </Page>
        )}
        {data && (
          <Page>
            <PageHeader
              eyebrow={`Shared by ${data.company_name}`}
              title="Collection evidence and ledger"
              sub={`EPR year ${yearName(data.epr_year)}: ${weight(collected)} collected. Open any batch to see its evidence, or check the hash chain again.`}
            />
            <Suspense fallback={null}>
              <LedgerExplorer
                rows={data.batches}
                title="Batches"
                load={(id) => q.auditDropoff(token, id)}
                verify={async () => {
                  const now = await api.audit(token);
                  return { ok: now.ledger_ok, checked: now.latest_seq, latest_seq: now.latest_seq, latest_hash: now.latest_hash };
                }}
              />
            </Suspense>
          </Page>
        )}
      </main>
      <Footer en />
    </div>
  );
}
