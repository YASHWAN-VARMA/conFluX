import type { Answer } from "../types";
import { isDispute, isUnavailable } from "../lib/format";

export type Tone = "answer" | "uncertain" | "unavailable" | "dispute" | "contradicts" | "agrees" | "ambiguous";

export function toneOf(a: Answer): Tone {
  const r = a.check?.result;
  if (r === "agrees") return "agrees";
  if (r === "contradicts") return "contradicts";
  if (r === "ambiguous") return "ambiguous";
  if (isUnavailable(a)) return "unavailable";
  if (isDispute(a)) return "dispute";
  return a.verdict === "uncertain" ? "uncertain" : "answer";
}

const LABEL: Record<Tone, string> = {
  answer: "Approved answer",
  uncertain: "No approved answer",
  // refuse and abstain share one label on purpose: the UI must not reveal which one happened.
  unavailable: "Not available",
  dispute: "Approvals disagree",
  agrees: "Matches the record",
  contradicts: "Contradicts the record",
  ambiguous: "More than one value",
};

export default function VerdictIndicator({ answer }: { answer: Answer }) {
  const tone = toneOf(answer);
  return (
    <span className={`verdict ${tone}`}>
      <i aria-hidden="true" />
      {LABEL[tone]}
    </span>
  );
}
