import { Check, TriangleAlert, X } from "lucide-react";
import { cn } from "@/lib/utils";

const VARIANTS = {
  ok: { box: "bg-primary text-white", badge: "bg-white/20", Icon: Check },
  warn: { box: "border border-amber-200 bg-warning-soft text-warning-foreground", badge: "bg-warning text-white", Icon: TriangleAlert },
  bad: { box: "border border-red-200 bg-danger-soft text-danger-foreground", badge: "bg-danger text-white", Icon: X },
};

export function StatusBanner({ variant, title, children }: { variant: keyof typeof VARIANTS; title: React.ReactNode; children?: React.ReactNode }) {
  const v = VARIANTS[variant];
  return (
    <div className={cn("flex items-center gap-3.5 rounded-2xl p-4", v.box)}>
      <div className={cn("grid size-12 shrink-0 place-items-center rounded-full [&_svg]:size-6", v.badge)}>
        <v.Icon strokeWidth={3} />
      </div>
      <div>
        <div className={cn("font-bold leading-tight", variant === "ok" ? "text-2xl" : "text-xl")}>{title}</div>
        {children && <small className="mt-1 block text-[13px] opacity-90">{children}</small>}
      </div>
    </div>
  );
}
