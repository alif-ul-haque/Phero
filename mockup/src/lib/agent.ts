/**
 * Names the backend sends for the drop-off agent (SRS Appendix A, UI-04, UI-05).
 * Keep in step with:
 *   - steps:   backend/src/phero/infrastructure/ai/agent/dropoff/agent.py (graph nodes)
 *   - reasons: backend/src/phero/domain/reason_codes.py (ReasonCode, severity_of)
 * Every step and reason needs an English and a Bangla label: `step.<name>` and
 * `reason.<CODE>` in i18n/en.json and i18n/bn.json. The typecheck fails if one is missing.
 */

/** Steps on the normal path, in the order the processing screen shows them. */
export const MAIN_STEPS = [
  "quality_gate",
  "detect",
  "attribute_brands",
  "check_weight",
  "check_integrity",
  "decide",
  "accept",
  "payout",
  "notify",
] as const;

/** Steps a drop-off passes through only on a retake, a hold, a block or a rejection. */
export const BRANCH_STEPS = ["mark_retake", "request_retake", "mark_held", "human_review", "close_blocked", "close_rejected"] as const;

export const AGENT_STEPS = [...MAIN_STEPS, ...BRANCH_STEPS] as const;
export type AgentStep = (typeof AGENT_STEPS)[number];

export const REASON_CODES = [
  "QUALITY_BLUR",
  "QUALITY_DARK",
  "QUALITY_NO_MAT",
  "QUALITY_TOO_FEW_ITEMS",
  "RETAKES_EXHAUSTED",
  "DUP_EXACT",
  "DUP_NEAR",
  "SIMILAR_PHOTO",
  "GPS_FAR",
  "GPS_MISSING",
  "OVER_DAILY_CAP",
  "WEIGHT_IMPLAUSIBLE",
  "SCALE_MISMATCH",
  "SCALE_UNREADABLE",
  "VELOCITY_COLLECTOR",
  "VELOCITY_SHOP",
  "EXIF_TIME_SKEW",
  "EXIF_MISSING",
  "ANOMALY_HIGH",
  "UNKNOWN_SHARE_HIGH",
  "MODEL_ERROR",
  "CHECK_ERROR",
] as const;
export type ReasonCode = (typeof REASON_CODES)[number];

/** quality → ask for a retake · warn → shown, never changes the decision · hold → a person decides · block → no payout. */
export type Severity = "quality" | "warn" | "hold" | "block";

const QUALITY: readonly ReasonCode[] = ["QUALITY_BLUR", "QUALITY_DARK", "QUALITY_NO_MAT", "QUALITY_TOO_FEW_ITEMS"];
const BLOCK: readonly ReasonCode[] = ["DUP_EXACT", "DUP_NEAR"];
const WARN: readonly ReasonCode[] = ["GPS_MISSING", "EXIF_MISSING", "SCALE_UNREADABLE", "UNKNOWN_SHARE_HIGH"];

/** Same rule as the backend's severity_of(): anything not listed as softer or harder is a hold. */
export function severityOf(code: ReasonCode): Severity {
  if (BLOCK.includes(code)) return "block";
  if (WARN.includes(code)) return "warn";
  if (QUALITY.includes(code)) return "quality";
  return "hold";
}

export const isReasonCode = (x: string): x is ReasonCode => (REASON_CODES as readonly string[]).includes(x);
export const isAgentStep = (x: string): x is AgentStep => (AGENT_STEPS as readonly string[]).includes(x);

/** i18n keys for the labels. */
export const stepKey = (s: AgentStep) => `step.${s}` as const;
export const reasonKey = (c: ReasonCode) => `reason.${c}` as const;
export type AgentLabelKey = `step.${AgentStep}` | `reason.${ReasonCode}`;
