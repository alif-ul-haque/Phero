import { Navigate, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Page } from "@/components/layout/AppShell";
import { MatPhoto } from "@/components/art/MatPhoto";
import { Checks } from "@/components/Checks";
import { StatusBanner } from "@/components/StatusBanner";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { DATA } from "@/data/sample";
import { useFormat } from "@/lib/format";
import { useDropoff } from "@/state/dropoff";

export default function Blocked() {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const navigate = useNavigate();
  const { draft, update } = useDropoff();
  if (!draft.mat) return <Navigate to="/shop" replace />;

  const id = DATA.dropoff.id;
  const time = digits(DATA.dropoff.time);

  return (
    <Page phone className="space-y-3.5">
      <StatusBanner variant="bad" title={t("blk.title")}>
        {t("blk.sub", { id, time })}
      </StatusBanner>

      <Card>
        <div className="grid grid-cols-2 gap-2">
          <figure>
            <MatPhoto className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("blk.this")}</figcaption>
          </figure>
          <figure>
            <MatPhoto className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("blk.prev", { id, time })}</figcaption>
          </figure>
        </div>
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("blk.why")}</CardTitle>
        <Checks
          items={[
            { state: "bad", text: t("blk.w1") },
            { state: "bad", text: t("blk.w2") },
            { state: "warn", text: t("blk.w3") },
          ]}
        />
        <p className="mt-2.5 text-muted-foreground">{t("blk.retry")}</p>
      </Card>

      <Button
        className="w-full"
        onClick={() => {
          update({ mat: null, resubmit: false });
          navigate("/shop");
        }}
      >
        {t("blk.new")}
      </Button>
    </Page>
  );
}
