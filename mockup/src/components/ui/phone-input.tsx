import * as React from "react";
import { Input } from "./input";

const BN_DIGITS = "০১২৩৪৫৬৭৮৯";

/** Digits only, at most 11. Bangla digits count, and a pasted +880 prefix is dropped. */
function phoneDigits(raw: string) {
  let d = raw.replace(/[০-৯]/g, (c) => String(BN_DIGITS.indexOf(c))).replace(/\D/g, "");
  if (d.startsWith("880")) d = d.slice(2);
  return d.slice(0, 11);
}

/** "01711000014" → "01711-000014". The hyphen appears once the 5th digit is typed. */
export function formatPhone(raw: string) {
  const d = phoneDigits(raw);
  return d.length >= 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d;
}

/** Position in `formatted` just after its n-th digit. */
function caretAfterDigits(formatted: string, n: number) {
  if (n <= 0) return 0;
  let seen = 0;
  for (let i = 0; i < formatted.length; i++) {
    if (/\d/.test(formatted[i]) && ++seen === n) return formatted[i + 1] === "-" ? i + 2 : i + 1;
  }
  return formatted.length;
}

type Props = Omit<React.InputHTMLAttributes<HTMLInputElement>, "value" | "onChange"> & {
  value: string;
  onValueChange: (formatted: string) => void;
};

/** A Bangladesh mobile number field (01XXX-XXXXXX) that puts in the hyphen as you type. */
export const PhoneInput = React.forwardRef<HTMLInputElement, Props>(function PhoneInput({ value, onValueChange, ...props }, ref) {
  const inner = React.useRef<HTMLInputElement>(null);
  const caret = React.useRef<number | null>(null);
  React.useImperativeHandle(ref, () => inner.current!);

  React.useLayoutEffect(() => {
    const el = inner.current;
    if (el && caret.current !== null && document.activeElement === el) el.setSelectionRange(caret.current, caret.current);
    caret.current = null;
  });

  return (
    <Input
      ref={inner}
      type="tel"
      inputMode="tel"
      autoComplete="off"
      placeholder="01XXX-XXXXXX"
      maxLength={14}
      {...props}
      value={value}
      onChange={(e) => {
        const el = e.target;
        const pos = el.selectionStart ?? el.value.length;
        let before = phoneDigits(el.value.slice(0, pos)).length;
        let raw = el.value;
        // Backspace right after the hyphen removes the digit before it, not only the hyphen
        const deleting = (e.nativeEvent as InputEvent).inputType === "deleteContentBackward";
        if (deleting && phoneDigits(raw) === phoneDigits(value) && before > 0) {
          const digits = phoneDigits(raw);
          raw = digits.slice(0, before - 1) + digits.slice(before);
          before -= 1;
        }
        const next = formatPhone(raw);
        caret.current = caretAfterDigits(next, before);
        onValueChange(next);
      }}
    />
  );
});
