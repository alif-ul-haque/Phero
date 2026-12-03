/** Inline citation tag, e.g. [G-2], pointing to a guideline clause. */
export function Cite({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded border border-emerald-200 bg-white px-1 font-mono text-[0.8em] whitespace-nowrap text-primary-dark">[{children}]</span>
  );
}
