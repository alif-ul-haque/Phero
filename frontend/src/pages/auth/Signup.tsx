import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Check, Info, MapPin } from "lucide-react";
import { AuthSplit } from "@/components/layout/AuthSplit";
import { SmsToast } from "@/components/SmsToast";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PhoneInput } from "@/components/ui/phone-input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/state/auth";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { OTP_ERRORS, useOtp } from "./Login";

export const THANAS = [
  { en: "Mohammadpur", bn: "মোহাম্মদপুর", lat: 23.7662, lng: 90.3571 },
  { en: "Dhanmondi", bn: "ধানমন্ডি", lat: 23.7465, lng: 90.3760 },
  { en: "Mirpur", bn: "মিরপুর", lat: 23.8069, lng: 90.3687 },
  { en: "Tejgaon", bn: "তেজগাঁও", lat: 23.7639, lng: 90.3925 },
];

/** Shop sign-up. Brands and admins do not sign up: the Phero team creates those accounts. */
export default function Signup() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { signIn } = useAuth();
  const api = useApi();
  const otp = useOtp();
  const [registered, setRegistered] = useState(false);
  const [busy, setBusy] = useState(false);
  const bn = i18n.language === "bn";

  const [f, setF] = useState({ name: "", owner: "", phone: "", thana: "Mohammadpur", address: "", bin: false, terms: false });
  const [gps, setGps] = useState<{ lat: number; lng: number } | null>(null);
  const [gpsBusy, setGpsBusy] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const set = (patch: Partial<typeof f>) => setF((x) => ({ ...x, ...patch }));

  function locate() {
    const fallback = THANAS.find((x) => x.en === f.thana)!;
    if (!navigator.geolocation) return setGps({ lat: fallback.lat, lng: fallback.lng });
    setGpsBusy(true);
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setGps({ lat: p.coords.latitude, lng: p.coords.longitude });
        setGpsBusy(false);
      },
      () => {
        setGps({ lat: fallback.lat, lng: fallback.lng }); // permission refused: use the thana centre
        setGpsBusy(false);
      },
      { timeout: 8000 },
    );
  }

  async function run(step: () => Promise<void>) {
    setBusy(true);
    try {
      setError("");
      await step();
    } catch (err) {
      setError(errorText(t, err, { ...OTP_ERRORS, CONFLICT: "su.exists" }));
    } finally {
      setBusy(false);
    }
  }

  /** Apply (the shop starts as pending, FR-SHOP-01), then sign in with a one-time code.
      Same order as the backend: POST /shops is public, the code proves the phone. */
  function send(e: React.FormEvent) {
    e.preventDefault();
    if (!f.name.trim() || !f.owner.trim() || f.phone.replace(/\D/g, "").length < 11 || !f.address.trim() || !f.bin || !f.terms)
      return setError(t("su.error"));
    void run(async () => {
      if (!registered) {
        const thana = THANAS.find((x) => x.en === f.thana)!;
        await api.shops.register({
          name: f.name.trim(),
          owner: f.owner.trim(),
          phone: f.phone.trim(),
          thana: f.thana,
          address: f.address.trim(),
          lat: gps?.lat ?? thana.lat,
          lng: gps?.lng ?? thana.lng,
        });
        setRegistered(true);
      }
      await otp.send(f.phone);
    });
  }

  function verify(e: React.FormEvent) {
    e.preventDefault();
    void run(async () => {
      signIn(await otp.verify(f.phone, code));
      navigate("/shop", { replace: true });
    });
  }

  return (
    <AuthSplit wide title={t("auth.signupTitle")} points={[t("auth.s1"), t("auth.s2"), t("auth.s3"), t("auth.s4")]}>
      {otp.sms && <SmsToast text={otp.sms} onTap={() => setCode(otp.shown)} onClose={otp.closeSms} />}
      <h1 className="mb-1 text-2xl font-bold">{t("su.title")}</h1>
      <p className="mb-5 text-muted-foreground">{t("su.sub")}</p>

      <Card>
        {!otp.sent ? (
          <form onSubmit={send} noValidate className="space-y-4">
            <div>
              <Label htmlFor="name">{t("su.shopName")}</Label>
              <Input id="name" value={f.name} onChange={(e) => set({ name: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="owner">{t("su.owner")}</Label>
              <Input id="owner" value={f.owner} onChange={(e) => set({ owner: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="phone">{t("su.phone")}</Label>
              <PhoneInput id="phone" value={f.phone} onValueChange={(phone) => set({ phone })} />
            </div>
            <div className="grid gap-4 sm:grid-cols-[1fr_1.4fr]">
              <div>
                <Label htmlFor="thana">{t("su.thana")}</Label>
                <select
                  id="thana"
                  value={f.thana}
                  onChange={(e) => set({ thana: e.target.value })}
                  className="h-12 w-full rounded-[11px] border bg-card px-3 text-[17px] outline-none focus:border-primary"
                >
                  {THANAS.map((x) => (
                    <option key={x.en} value={x.en}>
                      {bn ? x.bn : x.en}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label htmlFor="address">{t("su.address")}</Label>
                <Input id="address" value={f.address} onChange={(e) => set({ address: e.target.value })} />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" variant="outline" size="sm" onClick={locate} disabled={gpsBusy}>
                <MapPin /> {t("su.gps")}
              </Button>
              {gps && (
                <span className="inline-flex items-center gap-1 text-sm text-primary-dark">
                  <Check className="size-4" /> {t("su.gpsOk")}
                </span>
              )}
            </div>
            <p className="-mt-2 text-xs text-muted-foreground">{t("su.gpsWhy")}</p>

            <label className="flex items-start gap-2.5 text-sm">
              <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={f.bin} onChange={(e) => set({ bin: e.target.checked })} />
              {t("su.bin")}
            </label>
            <label className="flex items-start gap-2.5 text-sm">
              <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={f.terms} onChange={(e) => set({ terms: e.target.checked })} />
              {t("su.terms")}
            </label>

            {error && <p className="text-sm font-semibold text-danger">{error}</p>}
            <Button type="submit" className="w-full" disabled={busy}>
              {t("su.submit")}
            </Button>
          </form>
        ) : (
          <form onSubmit={verify} noValidate className="space-y-4">
            <h2 className="text-lg font-bold">{t("su.verifyTitle")}</h2>
            <p className="text-sm text-muted-foreground">{t("login.otpSent", { phone: f.phone })}</p>
            <Input
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              className="text-center font-mono text-2xl tracking-[0.4em]"
              aria-label={t("login.otp")}
              autoFocus
            />
            {error && <p className="text-sm font-semibold text-danger">{error}</p>}
            <Button type="submit" className="w-full" disabled={busy}>
              {t("su.finish")}
            </Button>
          </form>
        )}
      </Card>

      <p className="mt-4 text-center text-sm">
        {t("su.have")}{" "}
        <Link to="/login?as=shopkeeper" className="font-semibold text-primary hover:underline">
          {t("w.login")}
        </Link>
      </p>
      <p className="mt-4 flex gap-2 rounded-xl border border-dashed px-3.5 py-3 text-[13px] text-muted-foreground">
        <Info className="mt-0.5 size-3.5 shrink-0" /> {t("su.others")}
      </p>
    </AuthSplit>
  );
}
