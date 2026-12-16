import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Copy, KeyRound, Plus } from "lucide-react";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { dateTimeOf } from "@/lib/dropoff";
import type { BrandAccount } from "@/state/types";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

/** Brand and PRO accounts are created here; brands cannot sign up themselves. */
export default function Brands() {
  const { t } = useTranslation();
  const api = useApi();
  const listed = useSuspenseQuery({ queryKey: ["brands"], queryFn: () => api.brands.list() }).data;
  const [f, setF] = useState({ company: "", contact: "", email: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<BrandAccount | null>(null);
  // api mode: the server has no list endpoint yet, so keep what this page created
  const [made, setMade] = useState<BrandAccount[]>([]);
  const brands = api.mode === "local" ? listed : [...made, ...listed];

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const email = f.email.trim().toLowerCase();
    if (!f.company.trim() || !f.contact.trim() || !/^\S+@\S+\.\S+$/.test(email)) return setError("Fill in the company, a contact name and a valid email.");
    setError("");
    setBusy(true);
    try {
      const account = await api.brands.create({ company: f.company.trim(), contact: f.contact.trim(), email });
      setCreated(account);
      setMade((m) => [account, ...m]);
      setF({ company: "", contact: "", email: "" });
    } catch (err) {
      setError(errorText(t, err, { CONFLICT: "adm.brandExists" }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Brand and PRO accounts" sub="Create an account after the contract is signed. The contact logs in with email and the temporary password." />

      <div className="grid items-start gap-3.5 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardTitle className="mb-2">Accounts</CardTitle>
          {api.mode !== "local" && <p className="mb-2 text-sm text-muted-foreground">{t("adm.brandsNoList")}</p>}
          <div className="overflow-x-auto">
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
                {brands.map((b) => (
                  <tr key={b.id}>
                    <td className={td}>
                      <b>{b.company}</b>
                      <small className="block font-mono text-muted-foreground">{b.id}</small>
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
            {error && <p className="text-sm font-semibold text-danger">{error}</p>}
            <Button type="submit" className="w-full" disabled={busy}>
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
                Temporary password: <span className="font-mono font-bold">{created.password}</span>
                <button type="button" title="Copy" onClick={() => navigator.clipboard?.writeText(created.password)} className="text-primary">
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
