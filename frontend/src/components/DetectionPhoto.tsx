import { useTranslation } from "react-i18next";
import { DATA } from "@/data/sample";
import { cn } from "@/lib/utils";
import type { Detection } from "@/state/types";

const OTHER = "#9aa5a0";
export const classColor = (cls: string) => DATA.classes[cls as keyof typeof DATA.classes]?.color ?? OTHER;
export const className = (cls: string, lang: "en" | "bn") => DATA.classes[cls as keyof typeof DATA.classes]?.[lang] ?? cls.replace(/_/g, " ");
/** Brand keys come from the backend (e.g. "radhuni"); show the pilot name if we have one. */
export const brandName = (key: string) => DATA.brands[key as keyof typeof DATA.brands]?.name ?? key.charAt(0).toUpperCase() + key.slice(1);

/** The mat photo with the detector's boxes drawn on it. Boxes are (x1, y1, x2, y2) as fractions of
    the photo's width and height (backend application/ports/ml.py), so they fit any display size. */
export function DetectionPhoto({ src, detections, className: cls }: { src?: string; detections: Detection[]; className?: string }) {
  const { t } = useTranslation();
  if (!src) return <div className={cn("grid aspect-[4/3] place-items-center rounded-xl border bg-muted text-sm text-muted-foreground", cls)}>{t("res.noPhoto")}</div>;
  return (
    <div className={cn("relative overflow-hidden rounded-xl border bg-muted", cls)}>
      <img src={src} alt={t("app.matAlt")} className="block w-full" />
      {detections.map((d, i) => {
        const [x1, y1, x2, y2] = d.box;
        const color = classColor(d.cls);
        return (
          <span
            key={i}
            data-box={d.cls}
            className="absolute rounded-[3px] border-2"
            style={{ left: `${x1 * 100}%`, top: `${y1 * 100}%`, width: `${(x2 - x1) * 100}%`, height: `${(y2 - y1) * 100}%`, borderColor: color }}
          >
            {d.brand && (
              <b className="absolute -top-[18px] left-[-2px] rounded-sm px-1 text-[11px] leading-[16px] text-white whitespace-nowrap" style={{ background: color }}>
                {brandName(d.brand)}
              </b>
            )}
          </span>
        );
      })}
    </div>
  );
}
