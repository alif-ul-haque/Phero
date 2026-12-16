import { useState } from "react";
import { Check, Copy, ExternalLink, Link2, Plus } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { dateTimeOf } from "@/lib/dropoff";
import { useStore } from "@/state/store";
import { useBrand } from "./common";

export const shareUrl = (token: string) => `${window.location.origin}/verify/${token}`;

/** Read-only audit links a brand gives to its auditor, PRO or the regulator. */
export default function AuditLinks() {
  const brand = useBrand();
  const store = useStore();
  const [copied, setCopied] = useState<string | null>(null);
  const links = store.shareLinks.filter((l) => l.brandId === brand.id);

  async function copy(token: string) {
    await navigator.clipboard?.writeText(shareUrl(token));
    setCopied(token);
    setTimeout(() => setCopied(null), 1500);
  }

  return (
    <Page className="max-w-[900px]">
      <PageHeader
        eyebrow="Brand / PRO"
        title="Audit links"
        sub="Give an auditor, your PRO or the Department of Environment read-only access to the ledger behind your numbers: photos, GPS, checks and hashes. No login needed. Revoke a link at any time."
        actions={
          <Button onClick={() => store.createShareLink(brand.id)}>
            <Plus /> Create link
          </Button>
        }
      />
      <Card>
        <CardHeader>
          <CardTitle>Your links</CardTitle>
        </CardHeader>
        {links.length === 0 && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Link2 className="size-4" /> No links yet.
          </p>
        )}
        <ul className="divide-y">
          {links.map((l) => (
            <li key={l.token} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <p className={l.revoked ? "truncate font-mono text-sm text-muted-foreground line-through" : "truncate font-mono text-sm"}>{shareUrl(l.token)}</p>
                <small className="text-muted-foreground">Created {dateTimeOf(l.createdAt)}</small>
              </div>
              {l.revoked ? (
                <Badge variant="danger">Revoked</Badge>
              ) : (
                <>
                  <Badge variant="success">Active · read-only</Badge>
                  <Button size="sm" variant="outline" onClick={() => copy(l.token)}>
                    {copied === l.token ? <Check /> : <Copy />} {copied === l.token ? "Copied" : "Copy"}
                  </Button>
                  <a href={shareUrl(l.token)} target="_blank" rel="noopener" className="inline-flex h-8 items-center gap-1 px-2 text-sm font-semibold text-primary">
                    <ExternalLink className="size-4" /> Open
                  </a>
                  <Button size="sm" variant="ghost" onClick={() => store.revokeShareLink(l.token)}>
                    Revoke
                  </Button>
                </>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </Page>
  );
}
