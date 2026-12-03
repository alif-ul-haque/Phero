import { Navigate, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Page } from "@/components/layout/AppShell";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Checks, type CheckState } from "@/components/Checks";
import { StatusBanner } from "@/components/StatusBanner";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { DATA } from "@/data/sample";
import { useFormat } from "@/lib/format";
import { useDropoff } from "@/state/dropoff";

export default function Held() {
  const { t } = useTranslation();
  const { num, digits } = useFormat();
  const navigate = useNavigate();
  const { draft, kg, ocrKg, update } = useDropoff();
  if (!draft.mat) return <Navigate to="/shop" replace />;

  const mismatch = ocrKg > 0 && Math.abs(kg - ocrKg) / ocrKg > 0.05;
  const reasons: { state: CheckState; text: string }[] = [];
  if (mismatch) reasons.push({ state: "bad", text: t("held.w1", { typed: num(kg, 2), ocr: num(ocrKg, 2) }) });
  if (kg > DATA.rates.dailyCapKg) reasons.push({ state: "bad", text: t("held.w2", { cap: digits(DATA.rates.dailyCapKg) }) });
  reasons.push({ state: "warn", text: t("held.w3") });

  return (
    <Page phone className="space-y-3.5">
      <StatusBanner variant="warn" title={t("held.title")}>
        {t("held.sub")}
      </StatusBanner>

      <Card>
        <div className="grid grid-cols-2 gap-2">
          <figure>
            <MatPhoto className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("shop.mat")}</figcaption>
          </figure>
          <figure>
            <ScalePhoto kg={draft.scale === "sample" ? DATA.dropoff.sampleKg : kg} className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("shop.scale")}</figcaption>
          </figure>
        </div>
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("held.why")}</CardTitle>
        <Checks items={reasons} />
        <p className="mt-2.5 text-muted-foreground">{t("held.next")}</p>
      </Card>

      <Button
        className="w-full"
        onClick={() => {
          update({ kg: "" });
          navigate("/shop");
        }}
      >
        {t("held.back")}
      </Button>
    </Page>
  );
}
