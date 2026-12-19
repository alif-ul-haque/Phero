const tag = "rounded border border-emerald-200 bg-white px-1 font-mono text-[0.8em] whitespace-nowrap text-primary-dark";

/** Inline citation tag, e.g. [G-2], pointing to a guideline clause. With `onOpen` it is a link to the text of the clause. */
export function Cite({ children, href, onOpen }: { children: React.ReactNode; href?: string; onOpen?: () => void }) {
  if (!href) return <span className={tag}>[{children}]</span>;
  return (
    <a
      href={href}
      className={`${tag} underline underline-offset-2 hover:border-primary`}
      onClick={(e) => {
        if (!onOpen) return;
        e.preventDefault(); // stay on this page and do not add to the history
        onOpen();
      }}
    >
      [{children}]
    </a>
  );
}
