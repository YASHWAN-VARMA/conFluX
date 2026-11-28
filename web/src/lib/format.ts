import type { Answer, Citation } from "../types";

export const ROLES = ["External", "Staff", "Manager"] as const;

export const ROLE_ACCESS: Record<string, string> = {
  External: "no internal records",
  Staff: "internal records",
  Manager: "internal and restricted records",
};

export const EXAMPLE_QUESTIONS = [
  "What is the current approved release window for Atlas checkout, and why did it change?",
  "What was the approved release window before it changed?",
  "Anything I should know before I act on the release window for Atlas checkout?",
];

/** The workspace's as-of date; an unbounded one reads "Latest available". */
export const LATEST_AS_OF = "9999-12-31";

export function asOfLabel(d: string | null | undefined): string {
  if (!d || d.slice(0, 10) === LATEST_AS_OF) return "Latest available";
  return d;
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** Tenant ids are namespaced (`acme-D003`, `acme-PRJ-102`). Show the readable tail. */
export const shortId = (id: string): string => {
  const m = id.match(/([A-Z]{1,4}-?\d{1,4})$/);
  return m ? m[1] : id;
};

/** Neutral wording shared by refuse and abstain, so the two are indistinguishable. */
export const UNAVAILABLE_TEXT =
  "I don't have accessible evidence to answer that. The record may sit above your access " +
  "level, or it may not exist. I can't distinguish the two from here, which is deliberate.";

export function isUnavailable(a: Answer): boolean {
  return a.verdict === "refuse" || a.verdict === "abstain";
}

/** Two live approvals that disagree: uncertain, with a value and approved citations. */
export function isDispute(a: Answer): boolean {
  if (a.verdict !== "uncertain") return false;
  const approved = a.citations.filter((c) => c.status.toLowerCase() === "approved");
  return approved.length >= 2 && new Set(approved.map((c) => c.record_id)).size >= 2;
}

/** Citations carry no date; the timeline does, keyed by record id. */
export function dateForRecord(a: Answer, id: string): string {
  const hit = a.timeline.find((t) => t.record_id === id);
  return hit ? fmtDate(hit.at) : "";
}

export const ROLE_IN_ANSWER_LABEL: Record<string, string> = {
  current: "Current",
  previous: "Previous",
  rationale: "Rationale",
  rejected: "Rejected",
};

export function citationKey(c: Citation, i: number): string {
  return `${c.record_id}-${c.role_in_answer}-${i}`;
}

/** App roles map onto the viewer roles the access gate understands. */
export const APP_ROLE_TO_VIEWER: Record<string, "External" | "Staff" | "Manager"> = {
  admin: "Manager",
  manager: "Manager",
  staff: "Staff",
  external: "External",
};
