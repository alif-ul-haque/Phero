import { cn } from "@/lib/utils";

interface ProgressProps {
  value: number; // 0..100
  color?: string;
  marker?: number; // optional dashed marker position, 0..100
  className?: string;
}

export function Progress({ value, color, marker, className }: ProgressProps) {
  return (
    <div className={cn("relative h-3 rounded-full bg-muted", className)}>
      <div
        className="h-full rounded-full bg-primary"
        style={{ width: `${Math.min(100, Math.max(0, value))}%`, background: color }}
      />
      {marker !== undefined && (
        <div className="absolute -top-1 -bottom-1 border-l-2 border-dashed border-slate-400" style={{ left: `${marker}%` }} />
      )}
    </div>
  );
}
