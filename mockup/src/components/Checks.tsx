import { useTranslation } from "react-i18next";
import { Check as Tick, TriangleAlert, X } from "lucide-react";
import type { Check } from "@/api";
import { reasonKey } from "@/lib/agent";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";

const STYLE: Record<Check["result"], { cls: string; Icon: typeof Tick }> = {
  pass: { cls: "bg-primary-soft text-primary-dark", Icon: Tick },
  warn: { cls: "bg-warning-soft text-warning-foreground", Icon: TriangleAlert },
  hold: { cls: "bg-danger-soft text-danger", Icon: X },
  block: { cls: "bg-danger-soft text-danger", Icon: X },
};
const ORDER = { block: 0, hold: 1, warn: 2, pass: 3 };

/** The measured value and its limit, where they help to understand the check. */
function measured({ code, value, threshold }: Check): string | null {
  if (value === null || value === undefined) return null;
  switch (code) {
    case "SCALE_MISMATCH":
      return `${value} kg / ${threshold}`;
    case "OVER_DAILY_CAP":
      return `${Number(value).toFixed(2)} / ${Number(threshold)} kg`;
    case "GPS_FAR":
      return `${value} / ${threshold} m`;
    case "VELOCITY_COLLECTOR":
    case "VELOCITY_SHOP":
      return `${value} / ${threshold}`;
    case "UNKNOWN_SHARE_HIGH":
      return `${Math.round(Number(value) * 100)}%`;
    case "DUP_NEAR":
      return `pHash ${value} / 64`;
    case "QUALITY_TOO_FEW_ITEMS":
      return String(value);
    default:
      return null;
  }
}

/** The checks of a drop-off, the problems first. */
export function Checks({ items }: { items: Check[] }) {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const sorted = [...items].sort((a, b) => ORDER[a.result] - ORDER[b.result]);
  return (
    <ul className="space-y-1 text-[15px]">
      {sorted.map((c, i) => {
        const { cls, Icon } = STYLE[c.result];
        const value = measured(c);
        return (
          <li key={i} className="flex items-start gap-2.5 py-1" data-testid={`check-${c.code}`} data-result={c.result}>
            <span className={cn("mt-0.5 grid size-5 shrink-0 place-items-center rounded-full [&_svg]:size-3", cls)}>
              <Icon strokeWidth={3} />
            </span>
            <span className="flex-1">{t(c.result === "pass" ? `check.${c.code}` : reasonKey(c.code))}</span>
            {value && <small className="mt-0.5 shrink-0 text-muted-foreground tabular-nums">{digits(value)}</small>}
          </li>
        );
      })}
    </ul>
  );
}
