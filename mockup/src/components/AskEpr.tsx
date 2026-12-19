import { useId, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ExternalLink, SendHorizontal } from "lucide-react";
import { api, type Answer } from "@/api";
import { useErrorText } from "@/api/hooks";
import { Cite } from "@/components/Cite";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

const EXAMPLES = ["What is our collection target?", "Do city-corporation collections count toward our target?", "আমরা লক্ষ্যের কতটুকু সংগ্রহ করেছি?"];
const REF = /\[([A-Z]+-[^\]]+)\]/; // e.g. [EPR-10(2)]

function Reply({ answer }: { answer: Answer }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState("");
  const anchor = (ref: string) => `${id}-${ref}`;

  function show(ref: string) {
    setOpen(true);
    setShown(ref);
    // The list of sources opens first, then we go to the clause
    requestAnimationFrame(() => document.getElementById(anchor(ref))?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  }

  /** The answer, with every clause number as a link to the clause. */
  const text = answer.answer.split(REF).map((part, i) => {
    if (i % 2 === 0) return part;
    const cited = answer.citations.some((c) => c.ref === part);
    return (
      <Cite key={i} href={cited ? `#${anchor(part)}` : undefined} onOpen={() => show(part)}>
        {part}
      </Cite>
    );
  });

  return (
    <div className="rounded-xl rounded-br-sm bg-primary-soft px-3 py-2.5 text-sm" data-testid="answer">
      <p className="whitespace-pre-line">{text}</p>
      {answer.guard.fallback && (
        <Badge variant="warning" className="mt-2 whitespace-normal" data-testid="fallback">
          Put together by rules from your data and the clauses, without the language model
        </Badge>
      )}
      {answer.citations.length > 0 && (
        <details className="mt-2" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
          <summary className="cursor-pointer text-[13px] font-semibold text-primary-dark">Sources ({answer.citations.length})</summary>
          <ul className="mt-1.5 space-y-1.5 text-[13px]">
            {answer.citations.map((c) => (
              <li key={c.ref} id={anchor(c.ref)} className={cn("rounded-lg p-1.5", c.ref === shown && "bg-white")}>
                <Cite>{c.ref}</Cite> <b>{c.heading}</b>
                <p className="text-muted-foreground">{c.excerpt}</p>
                {c.source?.startsWith("https://") && (
                  <a href={c.source} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-primary-dark underline underline-offset-2">
                    Open the gazette (PDF) <ExternalLink className="size-3.5" />
                  </a>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** Questions about the EPR guideline and the brand's own numbers (FR-ASK). */
export function AskEpr() {
  const errorText = useErrorText();
  const [text, setText] = useState("");
  const [talk, setTalk] = useState<{ question: string; answer: Answer }[]>([]);
  const { mutate, isPending, error, variables } = useMutation({
    mutationFn: (question: string) => api.ask(question, /[\u0980-\u09ff]/.test(question) ? "bn" : "en"),
    onSuccess: (answer, question) => setTalk((list) => [...list, { question, answer }]),
  });
  const ask = (question: string) => {
    if (question.trim().length < 3 || isPending) return;
    setText("");
    mutate(question.trim());
  };

  return (
    <Card className="flex flex-col">
      <CardHeader>
        <CardTitle>Ask the EPR agent</CardTitle>
        <Badge>Beta</Badge>
      </CardHeader>
      <div className="max-h-[420px] flex-1 space-y-2 overflow-y-auto" aria-live="polite">
        {talk.map(({ question, answer }, i) => (
          <div key={i} className="space-y-2">
            <div className="rounded-xl rounded-bl-sm bg-muted px-3 py-2.5 text-sm font-semibold">{question}</div>
            <Reply answer={answer} />
          </div>
        ))}
        {isPending && <div className="rounded-xl bg-muted px-3 py-2.5 text-sm font-semibold opacity-60">{variables} …</div>}
        {error && <p className="text-sm font-semibold text-danger">{errorText(error)}</p>}
        {talk.length === 0 && !isPending && (
          <ul className="space-y-1.5">
            {EXAMPLES.map((x) => (
              <li key={x}>
                <button type="button" onClick={() => ask(x)} className="w-full rounded-lg border px-3 py-2 text-left text-sm hover:border-primary">
                  {x}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <Input value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="Your question" placeholder="Ask in English or বাংলা" className="h-10 text-sm" />
        <Button type="submit" className="h-10 px-3" aria-label="Ask" disabled={isPending}>
          <SendHorizontal />
        </Button>
      </form>
      <small className="mt-2 text-[13px] text-muted-foreground">Answers come from the guideline text with the clause cited, and from your own numbers in the database.</small>
    </Card>
  );
}
