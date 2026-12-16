import { useState } from "react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, Camera } from "lucide-react";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { reasonKey, severityOf } from "@/lib/agent";
import { compressImage, readExifTime } from "@/lib/capture";
import { useFormat } from "@/lib/format";
import type { DropoffRec } from "@/state/types";

/** The agent asked for a clearer mat photo (FR-DROP-07): take it, send it, watch the check resume. */
export function Retake({ rec }: { rec: DropoffRec }) {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const api = useApi();
  const navigate = useNavigate();
  const [photo, setPhoto] = useState<{ src: string; file: Blob; exifTakenAt?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const quality = (rec.reasons ?? []).filter((c) => severityOf(c) === "quality");

  async function send() {
    if (!photo) return;
    setBusy(true);
    setError("");
    setProgress(0);
    try {
      const { id } = await api.dropoffs.retake(rec.id, { file: photo.file, exifTakenAt: photo.exifTakenAt }, { onProgress: setProgress });
      navigate(`/shop/processing/${id}`);
    } catch (e) {
      setError(errorText(t, e, { PAYLOAD_TOO_LARGE: "shop.tooLarge" }));
      setBusy(false);
    }
  }

  return (
    <Card data-retake={rec.id}>
      <CardTitle className="mb-2">{t("res.retakeTitle")}</CardTitle>
      {quality.length > 0 && (
        <div className="mb-2.5 text-sm">
          <p className="text-muted-foreground">{t("res.retakeWhy")}</p>
          <ul className="mt-1 list-disc pl-5">
            {quality.map((c) => (
              <li key={c}>{t(reasonKey(c))}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="grid aspect-[10/7] place-items-center overflow-hidden rounded-[10px] bg-muted text-sm text-muted-foreground">
        {photo ? <img src={photo.src} alt={t("shop.mat")} className="size-full object-cover" /> : t("shop.noPhoto")}
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-2">
        <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-[9px] border bg-card px-3 text-sm font-semibold hover:border-primary">
          <Camera className="size-4" /> {photo ? t("shop.retake") : t("shop.take")}
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            disabled={busy}
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              e.target.value = "";
              // EXIF time first: compressing drops it
              const exifTakenAt = await readExifTime(f);
              const file = await compressImage(f);
              setPhoto({ src: URL.createObjectURL(file), file, exifTakenAt });
            }}
          />
        </label>
        <Button className="ml-auto" disabled={!photo || busy} onClick={send}>
          {busy ? (progress > 0 && progress < 1 ? t("shop.uploading", { pct: digits(Math.round(progress * 100)) }) : t("shop.sending")) : t("res.retakeSend")} <ArrowRight />
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm font-semibold text-danger">
          {error}
        </p>
      )}
    </Card>
  );
}
