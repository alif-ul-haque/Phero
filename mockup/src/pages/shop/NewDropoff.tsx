import { useEffect, useId, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { useQuery, useSuspenseQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { ArrowRight, Check, ChevronDown, MapPin, UserPlus, Users } from "lucide-react";
import { api, type Photo, type Reward } from "@/api";
import { q, queryClient, useChange, useErrorText, useMyShop } from "@/api/hooks";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { DemoPhotos } from "@/components/DemoPhotos";
import { PhotoButton } from "@/components/PhotoButton";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatPhone, PhoneInput } from "@/components/ui/phone-input";
import { useFormat } from "@/lib/format";
import { normPhone } from "@/lib/hash";
import { whereAmI } from "@/lib/place";
import { cn } from "@/lib/utils";
import { useDropoff } from "@/state/dropoff";

function Capture({ kind, step, photo, onChange }: { kind: "mat" | "scale"; step: number; photo: Photo | null; onChange: (p: Photo) => void }) {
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
        {photo ? <img src={photo.src} alt="" className="size-full object-cover" /> : t("shop.noPhoto")}
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <PhotoButton kind={kind} label={photo ? t("shop.retake") : t("shop.take")} onPhoto={onChange} />
        {photo?.demo && <Badge>{t("demo.badge")}</Badge>}
      </div>
    </div>
  );
}

/** The collector's phone field. Tapping it lists the shop's registered collectors; choosing one fills in the number. */
function CollectorPicker({ value, onChange }: { value: string; onChange: (phone: string) => void }) {
  const { t } = useTranslation();
  const { data: collectors } = useSuspenseQuery(q.collectors());
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const typed = normPhone(value);
  const exact = typed.length === 11 && collectors.some((c) => c.phone === typed);
  // While typing, narrow the list to numbers that contain the digits typed so far
  const list = exact || !typed ? collectors : collectors.filter((c) => c.phone.includes(typed));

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
              aria-selected={c.phone === typed}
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
              {c.phone === typed && <Check className="size-4 text-primary" />}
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
  const shop = useMyShop();
  const errorText = useErrorText();
  const { draft, update, reset } = useDropoff();
  const [error, setError] = useState("");
  const [sent, setSent] = useState(0);

  const phone = draft.phone || params.get("phone") || "";
  const digitsOnly = normPhone(phone);
  const complete = digitsOnly.length === 11;
  const lookup = useQuery({ ...q.collector(digitsOnly), enabled: complete });
  const known = complete ? lookup.data : undefined;
  const isNew = complete && lookup.data === null;

  // The reward that this collector likes is the first choice
  useEffect(() => {
    if (known) update({ reward: known.reward_pref });
  }, [known?.id]);

  const send = useChange(async ({ mat, scale }: { mat: Photo; scale: Photo }) => {
    if (isNew) {
      const made = await api.registerCollector({ phone: digitsOnly, name: draft.name.trim(), payout_msisdn: normPhone(draft.bkash) || digitsOnly, reward_pref: draft.reward });
      queryClient.setQueryData(q.collector(digitsOnly).queryKey, made); // a second try must not register again
    }
    // A drawn picture was not taken anywhere. For the demo it counts as taken at the shop.
    const place = mat.demo ? { lat: shop.lat, lng: shop.lng, accuracy: 10 } : await whereAmI();
    return api.submitDropoff({ key: draft.key, collectorPhone: digitsOnly, kg: draft.kg, reward: draft.reward, allOnMat: draft.allOnMat, mat, scale, place }, setSent);
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!complete) return setError(t("shop.phoneShort"));
    if (isNew && !draft.name.trim()) return setError(t("shop.errorName"));
    if (!draft.mat || !draft.scale || !(Number(draft.kg) > 0)) return setError(t("shop.error"));
    setError("");
    setSent(0);
    send.mutate(
      { mat: draft.mat, scale: draft.scale },
      {
        onSuccess: (id) => {
          reset();
          navigate(`/shop/processing/${id}`);
        },
      },
    );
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
              onChange={(p) => update({ phone: p })}
            />
            {known && (
              <small data-testid="known-collector" className="mt-1 flex items-center gap-1 text-[13px] text-primary-dark">
                <Check className="size-3.5" /> {t("shop.found", { name: known.name })}
              </small>
            )}
          </div>

          {isNew && (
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

          <div className="grid min-w-0 gap-3.5 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:grid-cols-2 lg:content-start">
          <div className="min-w-0 lg:col-span-2">
            <DemoPhotos chosen={draft.mat?.demo} onPick={(mat, scale, kg) => update({ mat, scale, kg })} />
          </div>
          <Capture kind="mat" step={1} photo={draft.mat} onChange={(mat) => update({ mat })} />
          <Capture
            kind="scale"
            step={2}
            photo={draft.scale}
            onChange={(scale) => update({ scale })}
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

          <label className="flex items-start gap-2.5 text-sm">
            <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={draft.allOnMat} onChange={(e) => update({ allOnMat: e.target.checked })} />
            {t("shop.allOnMat")}
          </label>

          <div className="flex items-start gap-2 rounded-[10px] bg-primary-soft px-3 py-2 text-sm text-primary-dark">
            <MapPin className="mt-0.5 size-4 shrink-0" /> {t(draft.mat?.demo ? "shop.gpsDemo" : "shop.gps")}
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
            {error || (send.error && errorText(send.error))}
          </p>
          <Button type="submit" className="w-full" disabled={send.isPending || (complete && lookup.isPending)}>
            {!send.isPending ? t("shop.submit") : sent > 0 && sent < 1 ? t("shop.uploading", { pct: digits(Math.round(sent * 100)) }) : t("shop.sending")} <ArrowRight />
          </Button>
          </div>
        </form>
      </PhoneFrame>
    </Page>
  );
}
