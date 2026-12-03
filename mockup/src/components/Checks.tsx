import { Check, TriangleAlert, X } from "lucide-react";
import { cn } from "@/lib/utils";

export type CheckState = "ok" | "warn" | "bad";

const STYLE: Record<CheckState, { cls: string; Icon: typeof Check }> = {
  ok: { cls: "bg-primary-soft text-primary-dark", Icon: Check },
  warn: { cls: "bg-warning-soft text-warning-foreground", Icon: TriangleAlert },
  bad: { cls: "bg-danger-soft text-danger", Icon: X },
};

/** A list of pass/warn/fail checks, as the fraud agent reports them. */
export function Checks({ items }: { items: { state: CheckState; text: React.ReactNode }[] }) {
  return (
    <ul className="space-y-1 text-[15px]">
      {items.map(({ state, text }, i) => {
        const { cls, Icon } = STYLE[state];
        return (
          <li key={i} className="flex items-start gap-2.5 py-1">
            <span className={cn("mt-0.5 grid size-5 shrink-0 place-items-center rounded-full [&_svg]:size-3", cls)}>
              <Icon strokeWidth={3} />
            </span>
            <span>{text}</span>
          </li>
        );
      })}
    </ul>
  );
}
