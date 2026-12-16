// Checks that src/lib/agent.ts lists the same agent steps and reason codes (with the
// same severities) as the backend. Run from frontend/: npm run check:agent
import { readFileSync } from "node:fs";

const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const ts = read("../src/lib/agent.ts");
const py = read("../../backend/src/phero/domain/reason_codes.py");
const graph = read("../../backend/src/phero/infrastructure/ai/agent/dropoff/agent.py");

const quoted = (text) => [...text.matchAll(/"([A-Za-z_]+)"/g)].map((m) => m[1]);
const section = (src, re) => {
  const m = src.match(re);
  if (!m) throw new Error(`not found: ${re}`);
  return m[1];
};

const tsSteps = [...quoted(section(ts, /MAIN_STEPS = \[([\s\S]*?)\]/)), ...quoted(section(ts, /BRANCH_STEPS = \[([\s\S]*?)\]/))];
const tsCodes = quoted(section(ts, /REASON_CODES = \[([\s\S]*?)\]/));
const tsSeverity = (name) => quoted(section(ts, new RegExp(`const ${name}: [^=]+= \\[([^\\]]*)\\]`)));

const pySteps = quoted(section(graph, /NODE_NAMES[^=]*= \(([\s\S]*?)\)/));
const pyCodes = [...py.matchAll(/^\s+([A-Z_]+) = "\1"$/gm)].map((m) => m[1]);
const pySeverity = (name) => [...section(py, new RegExp(`${name} = frozenset\\(([\\s\\S]*?)\\)\\n`)).matchAll(/ReasonCode\.([A-Z_]+)/g)].map((m) => m[1]);

let bad = 0;
function same(label, mine, theirs) {
  const missing = theirs.filter((x) => !mine.includes(x));
  const extra = mine.filter((x) => !theirs.includes(x));
  if (missing.length || extra.length || mine.length !== theirs.length) {
    console.error(`✗ ${label}: missing in agent.ts ${JSON.stringify(missing)}, not in the backend ${JSON.stringify(extra)}`);
    bad++;
  } else console.log(`✓ ${label}: ${mine.length} match`);
}

same("agent steps", tsSteps, pySteps);
same("reason codes", tsCodes, pyCodes);
same("severity quality", tsSeverity("QUALITY"), pySeverity("_QUALITY"));
same("severity block", tsSeverity("BLOCK"), pySeverity("_BLOCK"));
same("severity warn", tsSeverity("WARN"), pySeverity("_WARN"));
process.exit(bad ? 1 : 0);
