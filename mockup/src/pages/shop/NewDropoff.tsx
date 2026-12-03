import { useState } from "react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, Camera, Check, MapPin } from "lucide-react";
import { Page, PhoneFrame } from "@/components/layout/AppShell";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { DATA } from "@/data/sample";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useDropoff, type Photo, type Reward } from "@/state/dropoff";
import { ShopHeader } from "./ShopHeader";

function Capture({ kind, step, photo, onChange }: { kind: "mat" | "scale"; step: number; photo: Photo; onChange: (p: Photo) => void }) {
  const { t } = useTranslation();
  const { digits } = useFormat();
  return (
    <div className={cn("rounded-[14px] border border-dashed border-slate-300 bg-[#fbfdfc] p-3", photo && "border-solid border-emerald-200 bg-[#f6fbf9]")}>
      <div className="flex items-start gap-2.5">
        <span className="grid size-[26px] shrink-0 place-items-center rounded-full bg-primary text-[13px] font-bold text-white">{digits(step)}</span>
        <div>
          <strong className="block leading-snug">{t(`shop.${kind}`)}</strong>
          <small className="text-[13px] text-muted-foreground">{t(`shop.${kind}Hint`)}</small>
        </div>
      </div>
      <div className="mt-2.5 grid aspect-[10/7] place-items-center overflow-hidden rounded-[10px] bg-muted text-sm text-muted-foreground">
        {!photo && t("shop.noPhoto")}
        {photo === "sample" && (kind === "mat" ? <MatPhoto className="size-full" /> : <ScalePhoto className="size-full" />)}
        {photo && photo !== "sample" && <img src={photo} alt="" className="size-full object-cover" />}
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-[9px] border bg-card px-3 text-sm font-semibold hover:border-primary">
          <Camera className="size-4" /> {photo ? t("shop.retake") : t("shop.take")}
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onChange(URL.createObjectURL(f)); // stays in the browser
            }}
          />
        </label>
        <Button variant="link" size="sm" onClick={() => onChange("sample")}>
          {t("shop.sample")}
        </Button>
      </div>
    </div>
  );
}

export default function NewDropoff() {
  const { t, i18n } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const { draft, update } = useDropoff();
  const [error, setError] = useState(false);
  const name = i18n.language === "bn" ? DATA.picker.nameBn : DATA.picker.name;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!draft.mat || !draft.scale || !(parseFloat(draft.kg) > 0)) {
      setError(true);
      return;
    }
    update({ resubmit: false });
    navigate("/shop/processing");
  }

  return (
    <Page phone>
      <PhoneFrame>
        <ShopHeader />
        <h1 className="mt-3.5 mb-3 text-2xl font-bold">{t("shop.title")}</h1>
        <form onSubmit={submit} noValidate className="space-y-3.5">
          <div>
            <Label htmlFor="phone">{t("shop.phone")}</Label>
            <Input id="phone" type="tel" inputMode="tel" autoComplete="off" value={draft.phone} onChange={(e) => update({ phone: e.target.value })} />
            <small className="mt-1 flex items-center gap-1 text-[13px] text-primary-dark">
              <Check className="size-3.5" /> {t("shop.found", { name })}
            </small>
          </div>

          <Capture kind="mat" step={1} photo={draft.mat} onChange={(mat) => update({ mat })} />
          <Capture
            kind="scale"
            step={2}
            photo={draft.scale}
            onChange={(scale) => update(scale === "sample" && !draft.kg ? { scale, kg: DATA.dropoff.sampleKg.toFixed(2) } : { scale })}
          />

          <div>
            <Label htmlFor="kg">
              {digits(3)}. {t("shop.kg")}
            </Label>
            <div className="relative">
              <Input
                id="kg"
                type="number"
                step="0.01"
                min="0"
                inputMode="decimal"
                placeholder="0.00"
                value={draft.kg}
                onChange={(e) => update({ kg: e.target.value })}
                className="pr-12 text-2xl font-bold"
              />
              <b className="absolute top-1/2 right-3.5 -translate-y-1/2 text-muted-foreground">kg</b>
            </div>
            <small className="mt-1 block text-[13px] text-muted-foreground">{t("shop.kgHint")}</small>
          </div>

          <div className="flex items-center gap-2 rounded-[10px] bg-primary-soft px-3 py-2 text-sm text-primary-dark">
            <MapPin className="size-4" /> {t("shop.gps", { m: digits(DATA.dropoff.gpsMeters) })}
          </div>

          <div>
            <Label>{t("shop.reward")}</Label>
            <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-muted p-1">
              {(["bkash", "discount"] as Reward[]).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => update({ reward: r })}
                  className={cn(
                    "rounded-[9px] py-2.5 text-sm font-semibold text-muted-foreground",
                    draft.reward === r && "bg-card text-primary-dark shadow-sm",
                  )}
                >
                  {t(r === "bkash" ? "shop.bkash" : "shop.discount")}
                </button>
              ))}
            </div>
          </div>

          <p className="min-h-5 text-sm font-semibold text-danger" role="alert">
            {error && t("shop.error")}
          </p>
          <Button type="submit" className="w-full">
            {t("shop.submit")} <ArrowRight />
          </Button>
          <p className="text-center text-[13px] text-muted-foreground">{t("shop.tip")}</p>
        </form>
      </PhoneFrame>
    </Page>
  );
}
