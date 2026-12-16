import { CircleCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { MatPhoto } from "@/components/art/MatPhoto";
import { cn } from "@/lib/utils";

/** Login and sign-up: the form alone on a phone; on a desktop, a panel explaining Phero sits beside it. */
export function AuthSplit({ title, points, wide, children }: { title: string; points: string[]; wide?: boolean; children: React.ReactNode }) {
  const { t } = useTranslation();
  return (
    <div
      className={cn(
        "mx-auto px-4 pt-10 pb-4 sm:px-6 lg:grid lg:max-w-[1160px] lg:items-start lg:gap-12 lg:pt-14",
        wide ? "max-w-[520px] lg:grid-cols-[minmax(0,1fr)_520px]" : "max-w-[460px] lg:grid-cols-[minmax(0,1fr)_460px]",
      )}
    >
      <aside className="sticky top-24 hidden rounded-3xl bg-gradient-to-br from-primary to-primary-dark p-9 text-white shadow-card lg:block">
        <p className="text-sm font-semibold tracking-wide uppercase opacity-80">{t("w.eyebrow")}</p>
        <h2 className="mt-2 text-[2rem] leading-tight font-bold">{title}</h2>
        <ul className="mt-6 space-y-3.5">
          {points.map((p) => (
            <li key={p} className="flex gap-3 text-[15px] leading-snug">
              <CircleCheck className="mt-0.5 size-5 shrink-0 opacity-90" /> {p}
            </li>
          ))}
        </ul>
        <div className="mt-8 max-w-[400px] overflow-hidden rounded-2xl bg-white p-2 shadow-lg">
          <MatPhoto boxes className="block w-full rounded-xl" />
        </div>
      </aside>
      <div>{children}</div>
    </div>
  );
}
