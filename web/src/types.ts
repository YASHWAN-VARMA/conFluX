/** Mirrors the Answer object returned by POST /ask. */

export type Verdict = "answer" | "uncertain" | "refuse" | "abstain";
export type Role = "External" | "Staff" | "Manager";

export interface Citation {
  record_id: string;
  kind: string;
  status: string;
  quote: string;
  role_in_answer: string;
}

export interface TimelinePoint {
  at: string;
  value: string | null;
  status: string;
  record_id: string;
  reason: string | null;
  replaces: string | null;
}

export interface Item {
  record_id?: string | null;
  value?: string | null;
  status?: string;
  project?: string;
  label?: string;
  approved_value?: string | null;
}

export interface Person {
  person_id: string;
  name: string;
  role: string;
  team: string;
  why: string;
}

export interface Answer {
  verdict: Verdict;
  question: string;
  project_id: string | null;
  attribute: string | null;
  value: string | null;
  previous_value: string | null;
  reason: string | null;
  as_of: string | null;
  role: string | null;
  citations: Citation[];
  rejected: Citation[];
  withheld: Record<string, unknown>;
  confidence: number;
  text: string;
  intent: { kind?: string; parser?: string };
  timeline: TimelinePoint[];
  items: Item[];
  check: Record<string, string | null>;
  ask_whom: Person[];
  latency_ms: number;
}

export interface Suggestion {
  q: string;
  role: Role;
  as_of: string;
  intent: string;
}

export interface SuggestionGroup {
  label: string;
  why: string;
  items: Suggestion[];
}

export interface Project {
  project_id: string;
  project_name: string;
  records: number;
  restricted: number;
}
