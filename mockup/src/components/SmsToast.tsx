import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { MessageSquareText, X } from "lucide-react";

/** Incoming-SMS notification. Until the SMS gateway is connected, codes and messages
    are delivered to the screen. Tapping it fills the code in. */
export function SmsToast({ text, onTap, onClose }: { text: string; onTap?: () => void; onClose: () => void }) {
  const { t } = useTranslation();
  useEffect(() => {
    const id = setTimeout(onClose, 30_000);
    return () => clearTimeout(id);
  }, [text, onClose]);

  return (
    <div className="fixed inset-x-0 top-3 z-[2000] flex justify-center px-3" role="status">
      <div className="flex w-full max-w-[420px] animate-[sms-in_.35s_ease-out] items-start gap-3 rounded-2xl border bg-white/95 p-3 shadow-xl backdrop-blur">
        <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-white">
          <MessageSquareText className="size-5" />
        </span>
        <button type="button" className="min-w-0 flex-1 text-left" onClick={onTap}>
          <span className="flex justify-between text-xs text-muted-foreground">
            <b className="text-foreground">{t("app.name")}</b> {t("app.now")}
          </span>
          <span className="block text-sm">{text}</span>
        </button>
        <button type="button" onClick={onClose} className="tap text-muted-foreground hover:text-foreground" aria-label={t("app.dismiss")}>
          <X className="size-4" />
        </button>
      </div>
    </div>
  );
}
