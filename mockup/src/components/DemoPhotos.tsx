import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { ImageIcon } from "lucide-react";
import type { Photo } from "@/api";
import { demoPhoto, demoSets, demoUrl, type DemoSet } from "@/lib/demo";
import { cn } from "@/lib/utils";

const useSets = () => useQuery({ queryKey: ["demo-sets"], queryFn: demoSets, staleTime: Infinity }).data ?? [];

const Thumb = ({ name, label, active, onClick }: { name: string; label: string; active?: boolean; onClick: () => void }) => (
  <button
    type="button"
    onClick={onClick}
    data-testid={`demo-${name}`}
    className={cn("w-[84px] shrink-0 overflow-hidden rounded-lg border bg-card text-left hover:border-primary", active && "border-primary ring-2 ring-primary/30")}
  >
    <img src={demoUrl(name)} alt="" loading="lazy" className="aspect-[4/3] w-full object-cover" />
    <span className="block truncate px-1.5 py-1 text-[11px] font-semibold">{label}</span>
  </button>
);

/** Our drawn pictures for the demo. One tap fills in both photos and the weight. */
export function DemoPhotos({ chosen, onPick }: { chosen?: string; onPick: (mat: Photo, scale: Photo, kg: string) => void }) {
  const { t } = useTranslation();
  const sets = useSets();
  const label = (s: DemoSet, i: number) =>
    s.kind === "clean" ? t("demo.clean", { n: sets.slice(0, i + 1).filter((x) => x.kind === "clean").length }) : t(`demo.${s.kind}`);
  return (
    <section className="min-w-0 rounded-[14px] border bg-muted/50 p-3">
      <h2 className="flex items-center gap-1.5 text-sm font-bold">
        <ImageIcon className="size-4 text-primary" /> {t("demo.title")}
      </h2>
      <p className="mb-2 text-[13px] text-muted-foreground">{t("demo.sub")}</p>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {sets.map((s, i) => (
          <Thumb
            key={s.id}
            name={s.mat}
            label={label(s, i)}
            active={s.mat === chosen}
            onClick={async () => onPick(...(await Promise.all([demoPhoto(s.mat), demoPhoto(s.scale)])), s.kg)}
          />
        ))}
      </div>
    </section>
  );
}

/** The sharp picture that goes with the blurred one. */
export function DemoRetake({ onPick }: { onPick: (mat: Photo) => void }) {
  const { t } = useTranslation();
  const name = useSets().find((s) => s.retake)?.retake;
  return name ? <Thumb name={name} label={t("demo.sharp")} onClick={async () => onPick(await demoPhoto(name))} /> : null;
}
