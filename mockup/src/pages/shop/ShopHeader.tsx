import { useTranslation } from "react-i18next";
import { Badge } from "@/components/ui/badge";
import { DATA } from "@/data/sample";

export function ShopHeader() {
  const { t, i18n } = useTranslation();
  return (
    <div className="flex items-center justify-between gap-3 text-sm">
      <div>
        <div className="text-xs font-semibold text-muted-foreground">{t("shop.shop")}</div>
        <strong>{DATA.shop.name}</strong> · {i18n.language === "bn" ? DATA.shop.thanaBn : DATA.shop.thana}
      </div>
      <Badge variant="success">● {t("shop.online")}</Badge>
    </div>
  );
}
