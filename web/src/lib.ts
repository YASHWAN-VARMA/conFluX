import type { Answer, Role } from "./types";

/** The backend knows three viewer roles. The UI offers more job titles; each maps to one of them. */
export const UI_ROLES = ["Manager", "Employee", "Cashier", "Team Lead", "Admin", "External"] as const;

const ROLE_MAP: Record<string, Role> = {
  Manager: "Manager",
  Admin: "Manager",
  External: "External",
  Employee: "Staff",
  Cashier: "Staff",
  "Team Lead": "Staff",
};

/** Custom job titles fall back to Staff, the least privileged internal role. */
export const toBackendRole = (r: string): Role => ROLE_MAP[r] ?? "Staff";

export const DEFAULT_ASOF = "2026-08-12";

export const VERDICT: Record<Answer["verdict"], { label: string; tone: "green" | "amber" | "rose" | "slate" }> = {
  answer: { label: "Approved answer", tone: "green" },
  uncertain: { label: "Disputed, not safe to state", tone: "amber" },
  refuse: { label: "Refused for this role", tone: "rose" },
  abstain: { label: "No answer on record", tone: "slate" },
};

export const withheldCount = (a: Answer): number => Number(a.withheld?.records ?? 0) || 0;

export const approvedCitations = (a: Answer) =>
  a.citations.filter((c) => c.status.toLowerCase() === "approved" || c.role_in_answer === "answer");

export const LENS: Record<string, { view: string; steps: [string, string][] }> = {
  Manager: {
    view: "Owns outcomes, budget and exceptions. Needs to know who decided what, and whether it still holds.",
    steps: [
      ["Confirm the current source of truth", "Pick the record marked approved so the team does not follow a superseded version."],
      ["Review the decision history", "See why earlier choices were made before overriding them."],
      ["Resolve flagged conflicts", "Assign each conflict to an owner with a due date."],
      ["Approve or escalate exceptions", "Record the reason so the next manager inherits it."],
      ["Communicate the outcome", "Publish a short note linked to the records it came from."],
    ],
  },
  Employee: {
    view: "Needs a clear answer and the authority behind it, without chasing the original author.",
    steps: [
      ["Find the approved answer", "Start from the record marked approved."],
      ["Check it applies to you", "Access rules and scope show whether the guidance covers your team."],
      ["Follow the documented steps", "Each step links to the record that backs it."],
      ["Flag anything outdated", "Tell the owner so the fix reaches everyone."],
      ["Log what you learned", "Add a short note so the next person finds it faster."],
    ],
  },
  Cashier: {
    view: "Works at the counter in real time. Needs the short, correct answer fast and a safe path when unsure.",
    steps: [
      ["Use the quick answer", "A one-line rule for the situation in front of you."],
      ["Check the live limits", "Limits come from the current approved record."],
      ["Handle the exception path", "If it is outside your limit, the people list shows who to call."],
      ["Record the case", "Note what happened for end-of-shift review."],
      ["Report gaps", "Mark answers that were missing or unclear."],
    ],
  },
  "Team Lead": {
    view: "Bridges policy and practice. Needs to translate guidance for the team and spot drift early.",
    steps: [
      ["Brief the team on the current version", "Share the approved answer, not an old thread."],
      ["Map owners to each topic", "Know who to ask when the answer is uncertain."],
      ["Compare practice to policy", "Highlight where daily work has drifted."],
      ["Collect team questions", "Unanswered questions become knowledge requests."],
      ["Escalate unresolved conflicts", "Send them to the manager with context attached."],
    ],
  },
  Admin: {
    view: "Keeps the knowledge base trustworthy: ownership, freshness, permissions and audit trail.",
    steps: [
      ["Audit ownership", "Every record needs a named owner and backup."],
      ["Set review dates", "Stale records get flagged."],
      ["Review access rules", "Restricted material stays restricted, with a request path."],
      ["Merge duplicates and conflicts", "Keep one approved record and link the rest."],
      ["Publish an audit trail", "Show who changed what and why."],
    ],
  },
};

export const lens = (r: string) =>
  LENS[r] ?? {
    view: `Brings a ${r} perspective. The deck shows the same records, ordered by what this role needs to act on.`,
    steps: [
      ["Find the current record", "Start from the approved one."],
      ["Check scope and access", "Confirm the guidance applies to your role."],
      ["Follow the documented steps", "Each step cites its record."],
      ["Flag gaps or conflicts", "Tell the owner."],
      ["Share what you learned", "Add context for the next person."],
    ],
  };

export const PARTS: [string, string][] = [
  ["Overview", "#7dd3fc"],
  ["Docs & Assets", "#a78bfa"],
  ["Workflow", "#f0abfc"],
  ["Insights", "#fcd34d"],
  ["Action Plan", "#6ee7b7"],
];
