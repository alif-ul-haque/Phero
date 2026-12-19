import { Link } from "react-router";
import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, Download, Printer } from "lucide-react";
import { api } from "@/api";
import { useErrorText } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { Cite } from "@/components/Cite";
import { Button, buttonVariants } from "@/components/ui/button";
import { download } from "@/lib/download";
import { fmt, weight } from "@/lib/format";
import { CATEGORIES, PACKS, yearElapsed, yearName } from "@/lib/plastic";
import { BrandPage, useBrandData } from "./common";

/* EPR report: the document a brand or PRO files. The server makes the PDF; this page shows the same numbers. */

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

function H2({ children }: { children: React.ReactNode }) {
  return <h2 className="mt-7 mb-2.5 border-b pb-1.5 text-[17px] font-bold">{children}</h2>;
}


function Meta({ items }: { items: [string, React.ReactNode, boolean?][] }) {
  return (
    <dl className="mt-4 grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
      {items.map(([label, value, mono]) => (
        <div key={label}>
          <dt className="text-xs tracking-wide text-muted-foreground uppercase">{label}</dt>
          <dd className={mono ? "mt-0.5 font-mono text-xs break-all" : "mt-0.5 font-semibold"}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Report() {
  const d = useBrandData();
  const errorText = useErrorText();
  const pdf = useMutation({ mutationFn: () => api.report("pdf"), onSuccess: download });
  const sum = (key: "placed_on_market_kg" | "target_kg") => d.categories.reduce((s, c) => s + Number(c[key]), 0);
  const { main } = d;
  const num = `${th} text-right`;
  const right = `${td} text-right tabular-nums`;
  const foot = "border-t-2 border-foreground px-2 py-2";

  return (
    <Page className="max-w-[900px]">
      <div className="mb-3.5 flex items-center gap-2.5 print:hidden">
        <Link to="/brand" className={buttonVariants({ variant: "outline", size: "sm" })}>
          <ArrowLeft /> Dashboard
        </Link>
        <span className="flex-1" />
        {pdf.error && <span className="text-sm font-semibold text-danger">{errorText(pdf.error)}</span>}
        {api.mode === "api" ? (
          <Button size="sm" onClick={() => pdf.mutate()} disabled={pdf.isPending}>
            <Download /> {pdf.isPending ? "Making the PDF…" : "Download PDF"}
          </Button>
        ) : (
          <Button size="sm" onClick={() => window.print()}>
            <Printer /> Save as PDF
          </Button>
        )}
      </div>

      <article className="relative rounded-md border bg-card px-5 py-7 text-[15px] shadow-card sm:px-13 sm:py-11 print:border-0 print:p-0 print:shadow-none">
        <header className="flex items-start justify-between gap-5 border-b-[3px] border-primary pb-3.5">
          <div>
            <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Extended Producer Responsibility · plastic packaging</p>
            <h1 className="my-1 text-[1.6rem] font-bold">Collection and recycling report</h1>
            <p className="text-muted-foreground">Prepared by Phero for {d.company}</p>
          </div>
          <img src="/favicon.svg" alt="Phero" className="size-12" />
        </header>

        <Meta
          items={[
            ["Producer", d.company],
            ["EPR year", `${yearName(d.year)} (to ${d.updated})`],
            ["Collection area", `${d.thanas.map((t) => t.thana).join(", ")}, Dhaka`],
            ["Verified drop-offs", `${fmt(d.dropoffs)} at ${d.shops.length} partner shops`],
          ]}
        />

        <H2>1. Summary</H2>
        <p className="leading-relaxed">
          From the start of the EPR year to {d.updated}, Phero collected <b>{weight(d.total)}</b> of {d.company}'s plastic packaging through{" "}
          <b>{d.shops.length}</b> partner shops and <b>{fmt(d.dropoffs)}</b> verified drop-offs. {CATEGORIES[main.category].en} packaging reached{" "}
          <b>{fmt(Number(main.progress_pct), 1)}%</b> of its {Number(main.collect_target_pct)}% collection target <Cite>G-1</Cite>, while{" "}
          {fmt(yearElapsed(), 1)}% of the year has passed. None of this material came from city-corporation collection, which does not count toward the
          target <Cite>G-2</Cite>.
        </p>

        <H2>2. Collection against target, by EPR category</H2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Category</th>
                <th className={num}>Placed on market</th>
                <th className={num}>Target</th>
                <th className={num}>Collected</th>
                <th className={num}>% of target</th>
              </tr>
            </thead>
            <tbody>
              {d.categories.map((c) => (
                <tr key={c.category}>
                  <td className={td}>
                    {CATEGORIES[c.category].en}
                    <small className="block text-muted-foreground">{CATEGORIES[c.category].desc}</small>
                  </td>
                  <td className={right}>{weight(c.placed_on_market_kg)}</td>
                  <td className={right}>
                    {Number(c.target_kg) > 0 ? (
                      <>
                        {weight(c.target_kg)} <small className="text-muted-foreground">({Number(c.collect_target_pct)}%)</small>
                      </>
                    ) : (
                      "none"
                    )}
                  </td>
                  <td className={right}>{weight(c.collected_kg)}</td>
                  <td className={`${right} font-bold`}>{Number(c.target_kg) > 0 ? `${fmt(Number(c.progress_pct), 1)}%` : "–"}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="font-bold">
              <tr>
                <td className={foot}>Total</td>
                <td className={`${foot} text-right`}>{weight(sum("placed_on_market_kg"))}</td>
                <td className={`${foot} text-right`}>{weight(sum("target_kg"))}</td>
                <td className={`${foot} text-right`}>{weight(d.total)}</td>
                <td className={foot} />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="mt-2 text-sm text-muted-foreground">The producer enters its placed-on-market weight. Phero supplies the collected weight.</p>

        <H2>3. Where the material goes</H2>
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>Route</th>
              <th className={num}>Collected</th>
            </tr>
          </thead>
          <tbody>
            {d.routes.map(([name, kg]) => (
              <tr key={name}>
                <td className={td}>{name}</td>
                <td className={right}>{weight(kg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2.5">
          The kind of pack decides the route. Multilayer sachets that cannot be recycled go to energy recovery, which the guidelines accept as an
          end-of-life route <Cite>G-3</Cite>.
        </p>

        <H2>4. Collected by SKU</H2>
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>SKU</th>
              <th className={th}>Pack</th>
              <th className={th}>Category</th>
              <th className={num}>Collected</th>
            </tr>
          </thead>
          <tbody>
            {d.skus.map((s) => (
              <tr key={s.sku_id}>
                <td className={td}>{s.name}</td>
                <td className={td}>{PACKS[s.pack_type]}</td>
                <td className={td}>{CATEGORIES[s.epr_category].en}</td>
                <td className={right}>{weight(s.kg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-sm text-muted-foreground">
          How we attribute weight: each batch is billed by its weight on the scale, and its kg is split across brands by their weight share in the mat
          sample (item count × unit weight per SKU). Items we cannot attribute are reported as unattributed ({weight(d.unattributed)} so far). We never
          assign them to a brand by guessing.
        </p>

        <H2>5. Evidence and audit trail</H2>
        <p>
          Every drop-off links to its photos, GPS position, typed weight and scale-photo reading, the checks it passed and its payout, and is written to
          an append-only, hash-chained ledger. An auditor can open every batch and check the chain through a read-only{" "}
          <Link to="/brand/share" className="font-semibold text-primary">
            audit link
          </Link>
          .
        </p>

        <H2>Sources</H2>
        <ol className="list-decimal space-y-1 pl-5 text-sm">
          <li>
            <b>[G-1]</b> EPR Guidelines for Plastic Waste Management, 2026 (gazetted 13 Aug 2026): collection and recycling targets.
          </li>
          <li>
            <b>[G-2]</b> Same guidelines: waste collected by local authorities is excluded from producer targets.
          </li>
          <li>
            <b>[G-3]</b> Same guidelines: reuse, recycling, reprocessing and energy recovery as accepted routes.
          </li>
        </ol>
      </article>
    </Page>
  );
}

export default function EprReport() {
  return (
    <BrandPage>
      <Report />
    </BrandPage>
  );
}
