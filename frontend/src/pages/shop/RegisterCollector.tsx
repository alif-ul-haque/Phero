import { useState } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { CheckCircle2, PackagePlus } from "lucide-react";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PhoneInput } from "@/components/ui/phone-input";
import { Label } from "@/components/ui/label";
import { normPhone } from "@/lib/hash";
import { cn } from "@/lib/utils";
import type { Collector, Reward } from "@/state/types";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { findCollector, useAllCollectors, useMyShop } from "./common";

/** Collectors have no account: the shopkeeper registers them by phone number. */
export default function RegisterCollector() {
  const { t } = useTranslation();
  const api = useApi();
  const { shop } = useMyShop();
  const collectors = useAllCollectors();
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ phone: "", name: "", same: true, bkash: "", reward: "bkash" as Reward, consent: false });
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<Collector | null>(null);
  const set = (patch: Partial<typeof f>) => setF((x) => ({ ...x, ...patch }));
  const existing = findCollector(collectors, f.phone);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!f.name.trim() || normPhone(f.phone).length !== 11 || !f.consent || (!f.same && normPhone(f.bkash).length !== 11)) return setError(t("col.error"));
    if (existing) return setError(t("col.exists", { name: existing.name }));
    const c: Collector = {
      phone: f.phone.trim(),
      name: f.name.trim(),
      bkash: f.same ? f.phone.trim() : f.bkash.trim(),
      reward: f.reward,
      shopId: shop.id,
      since: new Date().toISOString(),
    };
    setBusy(true);
    try {
      setSaved(await api.collectors.register(c));
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setBusy(false);
    }
  }

  if (saved)
    return (
      <Page phone className="lg:max-w-[640px]">
        <PhoneFrame>
          <div className="text-center">
            <CheckCircle2 className="mx-auto size-12 text-primary" />
            <p className="mt-3 font-semibold">{t("col.saved", { name: saved.name, phone: saved.phone })}</p>
          </div>
          <div className="mt-5 grid gap-2">
            <Link to={`/shop/new?phone=${encodeURIComponent(saved.phone)}`} className={buttonVariants()}>
              <PackagePlus /> {t("col.dropoffNow", { name: saved.name })}
            </Link>
            <Link to="/shop/collectors" className={buttonVariants({ variant: "outline" })}>
              {t("col.title")}
            </Link>
          </div>
        </PhoneFrame>
      </Page>
    );

  return (
    <Page phone className="lg:max-w-[640px]">
      <PhoneFrame>
        <h1 className="text-2xl font-bold">{t("col.newTitle")}</h1>
        <p className="mb-4 text-sm text-muted-foreground">{t("col.newSub")}</p>
        <form onSubmit={submit} noValidate className="space-y-4">
          <div>
            <Label htmlFor="cphone">{t("shop.phone")}</Label>
            <PhoneInput id="cphone" value={f.phone} onValueChange={(phone) => set({ phone })} />
            {existing && <small className="mt-1 block text-[13px] text-warning-foreground">{t("col.exists", { name: existing.name })}</small>}
          </div>
          <div>
            <Label htmlFor="cname">{t("shop.cName")}</Label>
            <Input id="cname" value={f.name} onChange={(e) => set({ name: e.target.value })} />
          </div>
          <label className="flex items-center gap-2.5 text-sm">
            <input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={f.same} onChange={(e) => set({ same: e.target.checked })} />
            {t("col.sameBkash")}
          </label>
          {!f.same && (
            <div>
              <Label htmlFor="cbkash">{t("shop.cBkash")}</Label>
              <PhoneInput id="cbkash" value={f.bkash} onValueChange={(bkash) => set({ bkash })} />
            </div>
          )}
          <div>
            <Label>{t("col.prefer")}</Label>
            <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-muted p-1">
              {(["bkash", "discount"] as Reward[]).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => set({ reward: r })}
                  className={cn("rounded-[9px] py-2.5 text-sm font-semibold text-muted-foreground", f.reward === r && "bg-card text-primary-dark shadow-sm")}
                >
                  {t(r === "bkash" ? "shop.bkash" : "shop.discount")}
                </button>
              ))}
            </div>
          </div>
          <label className="flex items-start gap-2.5 text-sm">
            <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={f.consent} onChange={(e) => set({ consent: e.target.checked })} />
            {t("col.consent")}
          </label>
          {error && <p className="text-sm font-semibold text-danger">{error}</p>}
          <Button type="submit" className="w-full" disabled={busy}>
            {t("col.save")}
          </Button>
        </form>
      </PhoneFrame>
    </Page>
  );
}
