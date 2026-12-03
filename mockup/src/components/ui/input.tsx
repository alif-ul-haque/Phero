import * as React from "react";
import { cn } from "@/lib/utils";

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "h-12 w-full rounded-[11px] border bg-card px-3 text-[17px] outline-none transition focus:border-primary focus:ring-3 focus:ring-primary/20",
        className,
      )}
      {...props}
    />
  );
}
