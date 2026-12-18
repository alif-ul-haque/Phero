import { useState } from "react";
import { Copy, KeyRound, Plus } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type BrandAccount } from "@/api";
import { useChange, useErrorText } from "@/api/hooks";
import { dateTimeOf } from "@/lib/time";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

// The API has no list of accounts yet, so this page shows the ones made since it was opened.
const made: BrandAccount[] = [];

/** Brand and PRO accounts are created here; brands cannot sign up themselves. */
export default function Brands() {
  const errorText = useErrorText();
  const [f, setF] = useState({ company: "", contact: "", email: "" });
  const [error, setError] = useState("");
  const { mutate, data: created, error: refused, isPending } = useChange(async (input: Parameters<typeof api.createBrand>[0]) => {
    const account = await api.createBrand(input);
    made.unshift({ ...account, password: undefined });
    return account;
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const email = f.email.trim().toLowerCase();
    if (!f.company.trim() || !f.contact.trim() || !/^\S+@\S+\.\S+$/.test(email)) return setError("Fill in the company, a contact name and a valid email.");
    setError("");
    mutate({ company: f.company.trim(), contact: f.contact.trim(), email }, { onSuccess: () => setF({ company: "", contact: "", email: "" }) });
  }

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Brand and PRO accounts" sub="Create an account after the contract is signed. The contact logs in with email and the temporary password." />

      <div className="grid items-start gap-3.5 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardTitle className="mb-2">Accounts made today</CardTitle>
          {made.length === 0 && <p className="text-sm text-muted-foreground">None yet. An account you create shows up here until you reload the page.</p>}
          <div className="overflow-x-auto" hidden={made.length === 0}>
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={th}>Company</th>
                  <th className={th}>Contact</th>
                  <th className={th}>Login email</th>
                  <th className={th}>Created</th>
                </tr>
              </thead>
              <tbody>
                {made.map((b) => (
                  <tr key={b.email}>
                    <td className={td}>
                      <b>{b.company}</b>
                    </td>
                    <td className={td}>{b.contact}</td>
                    <td className={`${td} font-mono text-xs`}>{b.email}</td>
                    <td className={td}>{dateTimeOf(b.createdAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>New account</CardTitle>
          </CardHeader>
          <form onSubmit={submit} noValidate className="space-y-3">
            <div>
              <Label htmlFor="company">Company or PRO</Label>
              <Input id="company" value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} className="h-10 text-base" />
            </div>
            <div>
              <Label htmlFor="contact">Contact person</Label>
              <Input id="contact" value={f.contact} onChange={(e) => setF({ ...f, contact: e.target.value })} className="h-10 text-base" />
            </div>
            <div>
              <Label htmlFor="bemail">Login email</Label>
              <Input id="bemail" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} className="h-10 text-base" />
            </div>
            {(error || refused) && <p className="text-sm font-semibold text-danger" role="alert">{error || errorText(refused)}</p>}
            <Button type="submit" className="w-full" disabled={isPending}>
              <Plus /> Create account
            </Button>
          </form>

          {created && (
            <div className="mt-4 rounded-xl border border-emerald-200 bg-primary-soft p-3.5 text-sm">
              <p className="flex items-center gap-1.5 font-semibold text-primary-dark">
                <KeyRound className="size-4" /> Account created for {created.company}
              </p>
              <p className="mt-2">
                Email: <span className="font-mono">{created.email}</span>
              </p>
              <p className="flex items-center gap-2">
                Temporary password: <span className="font-mono font-bold" data-testid="new-password">{created.password}</span>
                <button type="button" title="Copy" onClick={() => navigator.clipboard?.writeText(created.password ?? "")} className="text-primary">
                  <Copy className="size-4" />
                </button>
              </p>
              <p className="mt-2 text-xs text-muted-foreground">Shown once. Send it to the contact through a separate channel.</p>
            </div>
          )}
        </Card>
      </div>
    </Page>
  );
}
