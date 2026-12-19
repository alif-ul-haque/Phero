import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { useMutation } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { ChartColumn, Info, ShieldCheck, Store } from "lucide-react";
import { AuthSplit } from "@/components/layout/AuthSplit";
import { SmsToast } from "@/components/SmsToast";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PhoneInput } from "@/components/ui/phone-input";
import { api, ApiError, type Role, type Session } from "@/api";
import { useErrorText } from "@/api/hooks";
import { ADMIN, BRAND, SHOP } from "@/data/accounts";
import { normPhone } from "@/lib/hash";
import { cn } from "@/lib/utils";
import { HOME, useAuth } from "@/state/auth";

const TABS: { role: Role; key: string; Icon: typeof Store }[] = [
  { role: "shopkeeper", key: "login.shop", Icon: Store },
  { role: "brand", key: "login.brand", Icon: ChartColumn },
  { role: "admin", key: "login.admin", Icon: ShieldCheck },
];

/** Phone + one-time code. Used by login and by shop sign-up. */
export function useOtp(phone: string) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [sms, setSms] = useState<{ code: string; text: string } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  /** Runs one step of the form and shows why it failed. */
  async function attempt(step: () => Promise<void>, explain: (e: unknown) => string = errorText) {
    setError("");
    setBusy(true);
    try {
      await step();
    } catch (e) {
      setError(explain(e));
    } finally {
      setBusy(false);
    }
  }

  return {
    sent,
    code,
    setCode,
    error,
    setError,
    busy,
    attempt,
    async send() {
      const { code: simulated } = await api.requestOtp(normPhone(phone));
      setSent(true);
      // Without an SMS gateway the server gives the code back, and it is shown on the screen
      if (simulated) setSms({ code: simulated, text: t("sms.code", { code: simulated }) });
    },
    verify: () => api.verifyOtp(normPhone(phone), code),
    toast: sms && <SmsToast text={sms.text} onTap={() => setCode(sms.code)} onClose={() => setSms(null)} />,
    reset: () => {
      setSent(false);
      setCode("");
      setSms(null);
      setError("");
    },
  };
}

/** Filled in when a pilot test account is chosen. */
type Prefill = { phone?: string; email?: string; password?: string };

function ShopLogin({ onDone, prefill }: { onDone: (s: Session) => void; prefill?: Prefill }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [phone, setPhone] = useState(prefill?.phone ?? "");
  const otp = useOtp(phone);

  function send(e: React.FormEvent) {
    e.preventDefault();
    // Here "wrong credentials" means that no shop has this number
    otp.attempt(otp.send, (x) => (x instanceof ApiError && x.code === "INVALID_CREDENTIALS" ? t("login.noShop") : errorText(x)));
  }

  function verify(e: React.FormEvent) {
    e.preventDefault();
    otp.attempt(async () => onDone(await otp.verify()));
  }

  return (
    <>
      {otp.toast}
      {!otp.sent ? (
        <form onSubmit={send} className="space-y-4" noValidate>
          <div>
            <Label htmlFor="phone">{t("login.phone")}</Label>
            <PhoneInput id="phone" value={phone} onValueChange={setPhone} autoFocus={!prefill} />
          </div>
          {otp.error && <p className="text-sm font-semibold text-danger" role="alert">{otp.error}</p>}
          <Button type="submit" className="w-full" autoFocus={!!prefill} disabled={otp.busy}>
            {t("login.sendOtp")}
          </Button>
        </form>
      ) : (
        <form onSubmit={verify} className="space-y-4" noValidate>
          <p className="text-sm text-muted-foreground">{t("login.otpSent", { phone })}</p>
          <div>
            <Label htmlFor="otp">{t("login.otp")}</Label>
            <Input
              id="otp"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={otp.code}
              onChange={(e) => otp.setCode(e.target.value.replace(/\D/g, ""))}
              className="text-center font-mono text-2xl tracking-[0.4em]"
              autoFocus
            />
          </div>
          {otp.error && <p className="text-sm font-semibold text-danger" role="alert">{otp.error}</p>}
          <Button type="submit" className="w-full" disabled={otp.busy}>
            {t("login.verify")}
          </Button>
          <button
            type="button"
            className="tap w-full text-sm text-muted-foreground hover:text-foreground"
            onClick={otp.reset}
          >
            {t("login.change")}
          </button>
        </form>
      )}
    </>
  );
}

function EmailLogin({ role, onDone, prefill }: { role: "brand" | "admin"; onDone: (s: Session) => void; prefill?: Prefill }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [email, setEmail] = useState(prefill?.email ?? "");
  const [password, setPassword] = useState(prefill?.password ?? "");
  const { mutate, error, isPending } = useMutation({ mutationFn: () => api.login(role, email.trim(), password), onSuccess: onDone });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    mutate();
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <div>
        <Label htmlFor="email">{t("login.email")}</Label>
        <Input id="email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div>
        <Label htmlFor="password">{t("login.password")}</Label>
        <Input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      {error && <p className="text-sm font-semibold text-danger" role="alert">{errorText(error)}</p>}
      <Button type="submit" className="w-full" autoFocus={!!prefill} disabled={isPending}>
        {t("login.submit")}
      </Button>
      <p className="flex gap-1.5 text-[13px] text-muted-foreground">
        <Info className="mt-0.5 size-3.5 shrink-0" /> {t(role === "brand" ? "login.brandNote" : "login.adminNote")}
      </p>
    </form>
  );
}

export default function Login() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { signIn } = useAuth();
  const role = (TABS.find((x) => x.role === params.get("as"))?.role ?? "shopkeeper") as Role;
  const next = params.get("next");
  // A chosen test account: its role, what to fill in, and a counter so choosing again refills the form
  const [pick, setPick] = useState<{ role: Role; fill: Prefill; n: number } | null>(null);
  const prefill = pick?.role === role ? pick.fill : undefined;

  // The server knows the role of an account, whichever tab it was typed into
  const done = (session: Session) => {
    signIn(session);
    const home = HOME[session.role];
    navigate(next?.startsWith(home) ? next : home, { replace: true });
  };

  return (
    <AuthSplit title={t("auth.loginTitle")} points={[t("auth.l1"), t("auth.l2"), t("auth.l3")]}>
      <h1 className="mb-1 text-2xl font-bold">{t("login.title")}</h1>
      <p className="mb-5 text-muted-foreground">{t("login.sub")}</p>

      <div className="mb-4 grid grid-cols-3 gap-1 rounded-xl bg-muted p-1" role="tablist">
        {TABS.map(({ role: r, key, Icon }) => (
          <button
            key={r}
            type="button"
            role="tab"
            aria-selected={role === r}
            onClick={() => setParams({ as: r }, { replace: true })}
            className={cn(
              "flex flex-col items-center gap-0.5 rounded-[9px] py-2 text-[13px] font-semibold text-muted-foreground sm:flex-row sm:justify-center sm:gap-1.5",
              role === r && "bg-card text-primary-dark shadow-sm",
            )}
          >
            <Icon className="size-4" /> {t(key)}
          </button>
        ))}
      </div>

      <Card>
        {role === "shopkeeper" ? (
          <ShopLogin key={`shop-${pick?.n ?? 0}`} prefill={prefill} onDone={done} />
        ) : (
          <EmailLogin key={`${role}-${pick?.n ?? 0}`} role={role} prefill={prefill} onDone={done} />
        )}
      </Card>

      <DemoAccounts
        chosen={prefill ? role : undefined}
        onPick={(r, fill) => {
          setPick((p) => ({ role: r, fill, n: (p?.n ?? 0) + 1 }));
          setParams({ as: r }, { replace: true });
        }}
      />

      {role === "shopkeeper" && (
        <p className="mt-4 text-center text-sm">
          {t("login.newShop")}{" "}
          <Link to="/signup" className="tap font-semibold text-primary hover:underline">
            {t("w.signupShop")}
          </Link>
        </p>
      )}
      <p className="mt-4 rounded-xl border border-dashed px-3.5 py-3 text-[13px] text-muted-foreground">{t("login.collector")}</p>

    </AuthSplit>
  );
}

/** Pilot test accounts, always shown. Choosing one opens its tab and fills in the form. */
function DemoAccounts({ chosen, onPick }: { chosen?: Role; onPick: (r: Role, fill: Prefill) => void }) {
  const { t } = useTranslation();
  const rows: { role: Role; label: string; Icon: typeof Store; cred: string; fill: Prefill }[] = [
    { role: "shopkeeper", label: t("login.shop"), Icon: Store, cred: `${SHOP.phone} (${SHOP.name})`, fill: { phone: SHOP.phone } },
    { role: "brand", label: t("login.brand"), Icon: ChartColumn, cred: `${BRAND.email} · ${BRAND.password}`, fill: { ...BRAND } },
    { role: "admin", label: t("login.admin"), Icon: ShieldCheck, cred: `${ADMIN.email} · ${ADMIN.password}`, fill: { email: ADMIN.email, password: ADMIN.password } },
  ];
  return (
    <section className="mt-4 rounded-2xl border bg-card p-3.5 text-sm shadow-card">
      <h2 className="font-semibold">{t("login.demo")}</h2>
      <p className="mb-2.5 text-[13px] text-muted-foreground">{t("login.demoHint")}</p>
      <ul className="space-y-1.5">
        {rows.map(({ role, label, Icon, cred, fill }) => (
          <li key={role}>
            <button
              type="button"
              onClick={() => onPick(role, fill)}
              className={cn(
                "flex w-full items-center gap-3 rounded-xl border border-transparent bg-muted px-3 py-2.5 text-left hover:border-primary",
                chosen === role && "border-primary bg-primary-soft",
              )}
            >
              <Icon className="size-4 shrink-0 text-primary-dark" />
              <span className="min-w-0 flex-1">
                <b className="block">{label}</b>
                <span className="block font-mono text-xs break-all text-muted-foreground">{cred}</span>
              </span>
              <span className="shrink-0 text-xs font-semibold text-primary">{chosen === role ? t("login.filled") : t("login.open")}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
