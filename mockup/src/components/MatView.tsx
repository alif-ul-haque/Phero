import { useTranslation } from "react-i18next";
import type { Detection, Dropoff } from "@/api";
import { brandColour, brandName } from "@/lib/brands";
import { CLASSES } from "@/lib/plastic";
import { cn } from "@/lib/utils";

/** The last photo of one kind: a retake replaces the first mat photo. */
export const photoOf = (d: Dropoff, kind: "mat" | "scale") =>
  d.images.filter((i) => i.kind === kind).sort((a, b) => b.attempt - a.attempt)[0];

/** A photo with the boxes that the detector found. A box has the colour of its brand, or is dashed without one. */
export function MatView({ src, detections = [], className }: { src: string; detections?: Detection[]; className?: string }) {
  const { t, i18n } = useTranslation();
  const bn = i18n.language === "bn";
  return (
    <div className={cn("relative overflow-hidden rounded-xl border bg-muted", className)} data-testid="mat-view">
      <img src={src} alt={t("shop.mat")} className="block w-full" />
      {detections.map(({ box: [x0, y0, x1, y1], brand, cls }, i) => (
        <div
          key={i}
          className={cn("absolute rounded-[3px] border-2", !brand && "border-dashed")}
          style={{ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%`, borderColor: brandColour(brand) }}
          title={brand ? brandName(brand, bn) : CLASSES[cls][bn ? "bn" : "en"]}
        >
          {brand && (
            <span className="absolute top-0 left-0 max-w-full truncate rounded-br-[3px] px-1 text-[9px] leading-[13px] font-semibold text-white sm:text-[10px]" style={{ background: brandColour(brand) }}>
              {brandName(brand, bn)}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

export function PhotoFigure({ src, caption, detections }: { src: string; caption: React.ReactNode; detections?: Detection[] }) {
  return (
    <figure>
      <MatView src={src} detections={detections} />
      <figcaption className="mt-1 text-center text-xs text-muted-foreground">{caption}</figcaption>
    </figure>
  );
}
