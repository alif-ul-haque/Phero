import { Link } from "react-router";
import { ArrowLeft, Printer } from "lucide-react";
import { Page } from "@/components/layout/AppShell";
import { Cite } from "@/components/Cite";
import { Button, buttonVariants } from "@/components/ui/button";
import { DATA } from "@/data/sample";
import { YEAR_ELAPSED, pctOfTarget, targetT, totalCollected } from "@/lib/epr";
import { fmt } from "@/lib/format";

/* EPR report preview: the document a brand or PRO files. Printable (Save as PDF). */

const C = DATA.company;
const EV = C.evidence;

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

function H2({ children }: { children: React.ReactNode }) {
  return <h2 className="mt-7 mb-2.5 border-b pb-1.5 text-[17px] font-bold">{children}</h2>;
}

function Note({ children }: { children: React.ReactNode }) {
  return <p className="my-2 rounded-lg bg-warning-soft px-3 py-2 text-[13px] text-warning-foreground print:hidden">{children}</p>;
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

export default function EprReport() {
  const flex = C.categories[0];
  const recycled = C.destinations.find((d) => d.kind === "Recycling")!.t;
  const energy = C.destinations.find((d) => d.kind === "Energy recovery")!.t;

  return (
    <Page className="max-w-[900px]">
      <div className="mb-3.5 flex items-center gap-2.5 print:hidden">
        <Link to="/brand" className={buttonVariants({ variant: "outline", size: "sm" })}>
          <ArrowLeft /> Dashboard
        </Link>
        <span className="flex-1" />
        <Button size="sm" onClick={() => window.print()}>
          <Printer /> Save as PDF
        </Button>
      </div>

      <article className="relative rounded-md border bg-card px-5 py-7 text-[15px] shadow-card sm:px-13 sm:py-11 print:border-0 print:p-0 print:shadow-none">
        <div className="absolute -top-3 right-7 rotate-3 rounded border-2 border-danger bg-white px-2.5 py-0.5 text-xs font-bold tracking-widest text-danger">
          SAMPLE · fictional data
        </div>

        <header className="flex items-start justify-between gap-5 border-b-[3px] border-primary pb-3.5">
          <div>
            <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Extended Producer Responsibility · plastic packaging</p>
            <h1 className="my-1 text-[1.6rem] font-bold">Collection and recycling report</h1>
            <p className="text-muted-foreground">
              Prepared by Phero for {C.name}, through {C.pro}
            </p>
          </div>
          <img src="/favicon.svg" alt="Phero" className="size-12" />
        </header>

        <Meta
          items={[
            ["Producer", C.name],
            ["EPR year", `${C.year} (to ${C.asOf})`],
            ["Collection area", `${C.thanas.map((t) => t.name).join(", ")}, Dhaka`],
            ["Report ID", "EPR-SCP-2026-12-03", true],
          ]}
        />

        <H2>1. Summary</H2>
        <p className="leading-relaxed">
          From the start of the EPR year to {C.asOf}, Phero collected <b>{fmt(totalCollected(), 2)} t</b> of {C.name}'s plastic packaging through{" "}
          <b>{EV.shops}</b> partner shops and <b>{fmt(EV.dropoffs)}</b> verified drop-offs by <b>{EV.pickers}</b> paid collectors. Flexible packaging,
          the hardest category to collect, reached <b>{fmt(pctOfTarget(flex), 1)}%</b> of its {C.targetPct}% collection target <Cite>G-1</Cite>, while{" "}
          {YEAR_ELAPSED}% of the year has passed. None of this material came from city-corporation collection, which does not count toward the target{" "}
          <Cite>G-2</Cite>.
        </p>
        <Note>In the build, the EPR agent writes this paragraph. Every number in it is computed by SQL from the ledger and checked before the report is issued.</Note>

        <H2>2. Collection against target, by EPR category</H2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Category</th>
                <th className={`${th} text-right`}>Placed on market</th>
                <th className={`${th} text-right`}>Target ({C.targetPct}%)</th>
                <th className={`${th} text-right`}>Collected</th>
                <th className={`${th} text-right`}>% of target</th>
              </tr>
            </thead>
            <tbody>
              {C.categories.map((c) => (
                <tr key={c.key}>
                  <td className={td}>
                    {c.key}
                    <small className="block text-muted-foreground">{c.desc}</small>
                  </td>
                  <td className={`${td} text-right`}>{fmt(c.placedT)} t</td>
                  <td className={`${td} text-right`}>{fmt(targetT(c), 1)} t</td>
                  <td className={`${td} text-right`}>{fmt(c.collectedT, 2)} t</td>
                  <td className={`${td} text-right font-bold`}>{fmt(pctOfTarget(c), 1)}%</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="font-bold">
              <tr>
                <td className="border-t-2 border-foreground px-2 py-2">Total</td>
                <td className="border-t-2 border-foreground px-2 py-2 text-right">{fmt(C.categories.reduce((s, c) => s + c.placedT, 0))} t</td>
                <td className="border-t-2 border-foreground px-2 py-2 text-right">{fmt(C.categories.reduce((s, c) => s + targetT(c), 0), 1)} t</td>
                <td className="border-t-2 border-foreground px-2 py-2 text-right">{fmt(totalCollected(), 2)} t</td>
                <td className="border-t-2 border-foreground" />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="mt-2 text-sm text-muted-foreground">The producer enters its placed-on-market tonnage. Phero supplies the collected tonnage.</p>

        <H2>3. Where the material went</H2>
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>Destination</th>
              <th className={th}>Route</th>
              <th className={`${th} text-right`}>Tonnes</th>
            </tr>
          </thead>
          <tbody>
            {C.destinations.map((d) => (
              <tr key={d.name}>
                <td className={td}>{d.name}</td>
                <td className={td}>{d.kind}</td>
                <td className={`${td} text-right`}>{fmt(d.t, 2)} t</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2.5">
          {fmt(recycled, 2)} t went to recycling. Multilayer sachets that cannot be recycled ({fmt(energy, 2)} t) went to energy recovery, which the
          guidelines accept as an end-of-life route <Cite>G-3</Cite>.
        </p>

        <H2>4. Collected by SKU</H2>
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>SKU</th>
              <th className={th}>Pack</th>
              <th className={th}>Category</th>
              <th className={`${th} text-right`}>Collected</th>
            </tr>
          </thead>
          <tbody>
            {C.skus.map((s) => (
              <tr key={s.sku}>
                <td className={td}>{s.sku}</td>
                <td className={td}>{s.pack}</td>
                <td className={td}>{s.cat}</td>
                <td className={`${td} text-right`}>{fmt(s.t, 2)} t</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-sm text-muted-foreground">
          How we attribute weight: each batch is billed by its weight on the scale, and its kg is split across brands by their weight share in the mat
          sample (item count × unit weight per SKU). Items we cannot attribute are reported as unattributed. We never assign them to a brand by guessing.
        </p>

        <H2>5. Evidence and audit trail</H2>
        <Meta
          items={[
            ["Verified drop-offs", fmt(EV.dropoffs)],
            ["Ledger entries", `seq ${fmt(EV.firstSeq)} – ${fmt(EV.lastSeq)}`, true],
            ["Last entry hash", EV.lastHash, true],
            ["Published daily root", EV.dailyRoot, true],
          ]}
        />
        <p className="mt-3">
          Every drop-off links to its photos, GPS position, typed weight and scale-photo reading, the fraud checks it passed and its payout. Anyone can
          recompute the hash chain with <span className="font-mono text-sm">GET /ledger/verify</span> and check it against the daily root we publish.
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
        <Note>In the build, each citation links to the exact clause, which the EPR agent retrieves from the official text.</Note>
      </article>
    </Page>
  );
}
