import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Camera } from "lucide-react";
import type { Photo } from "@/api";
import { buttonVariants } from "@/components/ui/button";
import { fromCamera } from "@/lib/photo";
import { cn } from "@/lib/utils";

/** Takes or chooses a photo. `kind` is the name for the tests. */
export function PhotoButton({ kind, label, onPhoto, primary }: { kind: "mat" | "scale"; label: string; onPhoto: (p: Photo) => void; primary?: boolean }) {
  const { t } = useTranslation();
  const [bad, setBad] = useState(false);
  return (
    <>
      <label className={cn(buttonVariants({ variant: primary ? "default" : "outline", size: primary ? "default" : "sm" }), "focus-within:outline-2 focus-within:outline-primary")}>
        <Camera /> {label}
        <input
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          data-testid={`photo-${kind}`}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (!file) return;
            setBad(false);
            try {
              onPhoto(await fromCamera(file));
            } catch {
              setBad(true); // not a picture, or a format that this browser cannot read
            }
          }}
        />
      </label>
      {bad && <span className="text-sm font-semibold text-danger">{t("err.INVALID_IMAGE")}</span>}
    </>
  );
}
