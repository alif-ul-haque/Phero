import { useEffect, useId, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, Camera, Check, ChevronDown, MapPin, UserPlus, Users } from "lucide-react";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatPhone, PhoneInput } from "@/components/ui/phone-input";
import { DATA } from "@/data/sample";
import { errorText } from "@/api/messages";
import { compressImage, getPosition, readExifTime, type Position } from "@/lib/capture";
import { useFormat } from "@/lib/format";
import { hashFile, normPhone } from "@/lib/hash";
import { cn } from "@/lib/utils";
import { useDropoff, type PhotoSel } from "@/state/dropoff";
import type { Reward } from "@/state/types";
import { useApi } from "@/api";
import { findCollector, useAllCollectors, useMyShop, useShopCollectors } from "./common";

const GPS_M = DATA.dropoff.gpsMeters;

function Capture({ kind, step, photo, samples, onChange }: { kind: "mat" | "scale"; step: number; photo: PhotoSel | null; samples: boolean; onChange: (p: PhotoSel) => void }) {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const sample = (variant: "A" | "B"): PhotoSel => ({ src: "sample", key: `sample-${kind}-${variant}`, variant });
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
        {photo?.src === "sample" && (kind === "mat" ? <MatPhoto variant={photo.variant} className="size-full" /> : <ScalePhoto className="size-full" />)}
        {photo && photo.src !== "sample" && <img src={photo.src} alt="" className="size-full object-cover" />}
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-[9px] border bg-card px-3 text-sm font-semibold hover:border-primary">
          <Camera className="size-4" /> {photo ? t("shop.retake") : t("shop.take")}
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              e.target.value = "";
              // The SHA-256 of the original file identifies the photo (the same file sent twice is
              // caught); the EXIF time must be read before compressing, which drops it.
              const [key, exifTakenAt] = await Promise.all([hashFile(f), readExifTime(f)]);
              const file = await compressImage(f);
              onChange({ src: URL.createObjectURL(file), key, variant: "A", file, exifTakenAt });
            }}
          />
        </label>
        {samples && (
        <span className="ml-auto flex items-center gap-1 text-[13px] text-muted-foreground">
          {t("shop.sample")}
          {(kind === "mat" ? (["A", "B"] as const) : (["A"] as const)).map((v, i) => (
            <button
              key={v}
              type="button"
              data-sample={`${kind}-${v}`}
              aria-label={`${t("shop.sample")} ${i + 1}`}
              onClick={() => onChange(sample(v))}
              className={cn(
                "grid size-8 place-items-center rounded-lg border bg-card font-semibold text-foreground hover:border-primary",
                photo?.key === sample(v).key && "border-primary bg-primary-soft text-primary-dark",
              )}
            >
              {digits(i + 1)}
            </button>
          ))}
        </span>
        )}
      </div>
    </div>
  );
}

/** The collector's phone field. Tapping it lists the shop's registered collectors; choosing one fills in the number. */
function CollectorPicker({ value, onChange }: { value: string; onChange: (phone: string) => void }) {
  const { t } = useTranslation();
  const collectors = useShopCollectors();
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const typed = normPhone(value);
  const exact = typed.length === 11 && collectors.some((c) => normPhone(c.phone) === typed);
  // While typing, narrow the list to numbers that contain the digits typed so far
  const list = exact || !typed ? collectors : collectors.filter((c) => normPhone(c.phone).includes(typed));

  function choose(phone: string) {
    onChange(formatPhone(phone));
    setOpen(false);
  }

  return (
    <div className="relative">
      <PhoneInput
        id="phone"
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        className="pr-11"
        value={value}
        onValueChange={(p) => {
          onChange(p);
          setOpen(true);
          setActive(0);
        }}
        onClick={() => setOpen(true)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
          if (!open || list.length === 0) return;
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setActive((i) => (i + (e.key === "ArrowDown" ? 1 : list.length - 1)) % list.length);
          }
          if (e.key === "Enter") {
            e.preventDefault();
            choose(list[Math.min(active, list.length - 1)].phone);
          }
        }}
      />
      <button
        type="button"
        tabIndex={-1}
        aria-label={t("shop.pickTitle")}
        onMouseDown={(e) => e.preventDefault()}
        onClick={() => {
          setOpen((o) => !o);
          document.getElementById("phone")?.focus();
        }}
        className="absolute top-0 right-0 grid h-12 w-11 place-items-center text-muted-foreground hover:text-foreground"
      >
        <ChevronDown className={cn("size-5 transition", open && "rotate-180")} />
      </button>
      {open && (
        <div id={listId} role="listbox" className="absolute inset-x-0 top-full z-20 mt-1 max-h-72 overflow-y-auto rounded-xl border bg-card p-1 shadow-lg">
          <p className="flex items-center gap-1.5 px-2.5 pt-1.5 pb-1 text-xs font-semibold text-muted-foreground">
            <Users className="size-3.5" /> {t("shop.pickTitle")}
          </p>
          {list.length === 0 && <p className="px-2.5 py-2 text-sm text-muted-foreground">{t("shop.pickNone")}</p>}
          {list.map((c, i) => (
            <button
              key={c.phone}
              type="button"
              role="option"
              aria-selected={normPhone(c.phone) === typed}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
              onClick={() => choose(c.phone)}
              className={cn("flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left", i === active && "bg-muted")}
            >
              <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary-soft text-sm font-bold text-primary-dark">{c.name.slice(0, 1)}</span>
              <span className="min-w-0 flex-1">
                <b className="block truncate text-[15px]">{c.name}</b>
                <small className="block font-mono text-[13px] text-muted-foreground">{formatPhone(c.phone)}</small>
              </span>
              {normPhone(c.phone) === typed && <Check className="size-4 text-primary" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function NewDropoff() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const api = useApi();
  const { shop } = useMyShop();
  const collectors = useAllCollectors();
  const { draft, update, reset } = useDropoff();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  // GPS starts when the form opens (10 s limit); null = still looking, undefined = none
  const [pos, setPos] = useState<Position | undefined | null>(null);
  useEffect(() => {
    if (api.mode === "api") void getPosition().then(setPos);
  }, [api.mode]);

  const phone = draft.phone || params.get("phone") || "";
  const complete = normPhone(phone).length === 11;
  const known = complete ? findCollector(collectors, phone) : undefined;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const kg = parseFloat(draft.kg);
    if (!complete) return setError(t("shop.phoneShort"));
    if (!known && !draft.name.trim()) return setError(t("shop.errorName"));
    if (!draft.mat || !draft.scale || !(kg > 0)) return setError(t("shop.error"));
    setError("");
    setBusy(true);
    setProgress(0);
    const captured = (p: PhotoSel) => ({ file: p.file, key: p.key, variant: p.variant, sample: p.src === "sample", exifTakenAt: p.exifTakenAt });
    try {
      let collector = known;
      if (!collector) collector = await api.collectors.register({ phone, name: draft.name.trim(), bkash: draft.bkash || phone, reward: draft.reward, shopId: shop.id });
      const { id } = await api.dropoffs.submit(
        {
          shopId: shop.id,
          collectorPhone: collector.phone,
          kg,
          reward: draft.reward,
          mat: captured(draft.mat),
          scale: captured(draft.scale),
          idempotencyKey: draft.key,
          capturedAt: new Date().toISOString(),
          gps: pos ?? undefined,
          allItemsOnMat: false,
        },
        { onProgress: setProgress },
      );
      reset();
      navigate(`/shop/processing/${id}`);
    } catch (err) {
      setError(errorText(t, err, { PAYLOAD_TOO_LARGE: "shop.tooLarge" }));
    } finally {
      setBusy(false);
    }
  }


  return (
    <Page phone>
      <PhoneFrame>
        <h1 className="mb-3 text-2xl font-bold lg:mb-5">{t("shop.title")}</h1>
        <form onSubmit={submit} noValidate className="grid gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)] lg:grid-rows-[auto_1fr] lg:gap-x-8">
          <div className="space-y-3.5">
          <div>
            <Label htmlFor="phone">{t("shop.phone")}</Label>
            <CollectorPicker
              value={phone}
              onChange={(p) => {
                const c = normPhone(p).length === 11 ? findCollector(collectors, p) : undefined;
                update({ phone: p, ...(c ? { reward: c.reward } : {}) });
              }}
            />
            {known && (
              <small className="mt-1 flex items-center gap-1 text-[13px] text-primary-dark">
                <Check className="size-3.5" /> {t("shop.found", { name: known.name })}
              </small>
            )}
          </div>

          {complete && !known && (
            <div className="space-y-3 rounded-[14px] border border-amber-200 bg-warning-soft/60 p-3">
              <p className="flex items-center gap-1.5 text-sm font-semibold text-warning-foreground">
                <UserPlus className="size-4" /> {t("shop.newCollector")}
              </p>
              <div>
                <Label htmlFor="cname">{t("shop.cName")}</Label>
                <Input id="cname" value={draft.name} onChange={(e) => update({ name: e.target.value })} />
              </div>
              <div>
                <Label htmlFor="cbkash">{t("shop.cBkash")}</Label>
                <PhoneInput id="cbkash" placeholder={phone} value={draft.bkash} onValueChange={(bkash) => update({ bkash })} />
              </div>
              <p className="text-xs text-muted-foreground">{t("shop.cConsent")}</p>
            </div>
          )}

          </div>

          <div className="grid gap-3.5 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:grid-cols-2 lg:content-start">
          <Capture kind="mat" step={1} photo={draft.mat} samples={api.mode === "local"} onChange={(mat) => update({ mat })} />
          <Capture
            kind="scale"
            step={2}
            photo={draft.scale}
            samples={api.mode === "local"}
            onChange={(scale) => update(scale.src === "sample" && !draft.kg ? { scale, kg: DATA.dropoff.sampleKg.toFixed(2) } : { scale })}
          />
          </div>

          <div className="space-y-3.5 lg:col-start-1 lg:row-start-2 lg:self-start">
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
            <MapPin className="size-4" />{" "}
            {api.mode === "local"
              ? t("shop.gps", { m: digits(GPS_M) })
              : pos === null
                ? t("shop.gpsWait")
                : pos
                  ? t("shop.gpsOn", { m: digits(Math.round(pos.accuracyM)) })
                  : t("shop.gpsOff")}
          </div>

          <div>
            <Label>{t("shop.reward")}</Label>
            <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-muted p-1">
              {(["bkash", "discount"] as Reward[]).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => update({ reward: r })}
                  className={cn("rounded-[9px] py-2.5 text-sm font-semibold text-muted-foreground", draft.reward === r && "bg-card text-primary-dark shadow-sm")}
                >
                  {t(r === "bkash" ? "shop.bkash" : "shop.discount")}
                </button>
              ))}
            </div>
          </div>

          <p className="min-h-5 text-sm font-semibold text-danger" role="alert">
            {error}
          </p>
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? (progress > 0 && progress < 1 ? t("shop.uploading", { pct: digits(Math.round(progress * 100)) }) : t("shop.sending")) : t("shop.submit")} <ArrowRight />
          </Button>
          </div>
        </form>
      </PhoneFrame>
    </Page>
  );
}
