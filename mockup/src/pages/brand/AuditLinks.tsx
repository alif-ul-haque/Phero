import { useState } from "react";
import { Check, Copy, ExternalLink, Link2, Plus } from "lucide-react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { api, type ShareLink } from "@/api";
import { q, useChange, useErrorText } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { dateTimeOf } from "@/lib/time";

export const shareUrl = (token: string) => `${window.location.origin}/verify/${token}`;

/** The server tells the secret part of a link only once, so this page keeps it until a reload. */
const tokens = new Map<string, string>();

const ended = (l: ShareLink) => Boolean(l.revokedAt) || Date.parse(l.expiresAt) < Date.now();

/** Read-only audit links a brand gives to its auditor, PRO or the regulator. */
export default function AuditLinks() {
  const errorText = useErrorText();
  const { data: links } = useSuspenseQuery(q.shareLinks());
  const create = useChange(async () => {
    const link = await api.createShareLink();
    if (link.token) tokens.set(link.id, link.token);
  });
  const revoke = useChange((id: string) => api.revokeShareLink(id));
  const error = create.error ?? revoke.error;
  const [copied, setCopied] = useState<string | null>(null);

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
        sub="Give an auditor, your PRO or the Department of Environment read-only access to the ledger behind your numbers: photos, GPS, checks and hashes. No login needed. A link works for 14 days, and you can revoke it at any time."
        actions={
          <Button disabled={create.isPending} onClick={() => create.mutate(undefined)}>
            <Plus /> Create link
          </Button>
        }
      />
      <Card>
        <CardHeader>
          <CardTitle>Your links</CardTitle>
        </CardHeader>
        {error && <p className="mb-2 text-sm font-semibold text-danger" role="alert">{errorText(error)}</p>}
        {tokens.size > 0 && <p className="mb-2 text-sm">Copy a new link now. For safety we show its address only until you leave or reload the app.</p>}
        {links.length === 0 && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Link2 className="size-4" /> No links yet.
          </p>
        )}
        <ul className="divide-y">
          {links.map((l) => {
            const token = l.token ?? tokens.get(l.id);
            return (
              <li key={l.id} className="flex flex-wrap items-center gap-3 py-3">
                <div className="min-w-0 flex-1">
                  <p className={ended(l) ? "truncate font-mono text-sm text-muted-foreground line-through" : "truncate font-mono text-sm"} data-testid="share-url">
                    {token ? shareUrl(token) : `Link ${l.id.slice(0, 8)}`}
                  </p>
                  <small className="text-muted-foreground">
                    Created {dateTimeOf(l.createdAt)} · works until {dateTimeOf(l.expiresAt)}
                    {!token && " · the address was shown once, when you made it"}
                  </small>
                </div>
                {ended(l) ? (
                  <Badge variant="danger">{l.revokedAt ? "Revoked" : "Expired"}</Badge>
                ) : (
                  <>
                    <Badge variant="success">Active · read-only</Badge>
                    {token && (
                      <>
                        <Button size="sm" variant="outline" onClick={() => copy(token)}>
                          {copied === token ? <Check /> : <Copy />} {copied === token ? "Copied" : "Copy"}
                        </Button>
                        <a href={shareUrl(token)} target="_blank" rel="noopener" className="inline-flex h-8 items-center gap-1 px-2 text-sm font-semibold text-primary">
                          <ExternalLink className="size-4" /> Open
                        </a>
                      </>
                    )}
                    <Button size="sm" variant="ghost" onClick={() => revoke.mutate(l.id)}>
                      Revoke
                    </Button>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      </Card>
    </Page>
  );
}
