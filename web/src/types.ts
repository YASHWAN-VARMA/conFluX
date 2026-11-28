/** Server contracts. `Answer` mirrors src/conflux/schema.py. */

export type Verdict = "answer" | "uncertain" | "refuse" | "abstain";
export type Role = "External" | "Staff" | "Manager";

export type View =
  | "search"
  | "project"
  | "projects"
  | "timeline"
  | "history"
  | "guard"
  | "status"
  | "bench"
  | "map"
  | "workspace";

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

export interface PersonRef {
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
  confidence: number;
  text: string;
  intent: { kind?: string; parser?: string };
  timeline: TimelinePoint[];
  items: Item[];
  check: Record<string, string | null>;
  ask_whom: PersonRef[];
  latency_ms: number;
  /** which engine answered: the deterministic ledger, or retrieval + model */
  mode?: "ledger" | "rag" | "extractive" | string;
  principal?: {
    auth: "demo" | "session";
    role: string;
    company: string;
    app_role: string | null;
  };
}

export interface Health {
  ok: boolean;
  records: number;
  claims: number;
  model: string;
  company?: string;
  auth?: string;
  db?: string;
  /** latest record in this workspace — the UI must not invent a date */
  as_of_default?: string | null;
  first_record?: string | null;
}

export interface Project {
  project_id: string;
  project_name: string;
  records: number;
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

export interface LogEntry {
  id: number;
  at: string;
  role: string;
  question: string;
  project_id: string | null;
  attribute: string | null;
  verdict: string;
  value: string | null;
  parser: string | null;
  latency_ms: number | null;
}

export interface BenchRow {
  query_id: string;
  role: string;
  as_of: string;
  verdict: string;
  value: string | null;
  score: number;
}

export interface BenchResult {
  summary: Record<string, number>;
  rows: BenchRow[];
}

export interface ProjectRecord {
  record_id: string;
  kind: string;
  ts: string;
  status: string;
  visibility: string;
  title: string | null;
  body: string | null;
  author_id: string | null;
}

export interface ProjectClaim {
  claim_id: string;
  record_id: string;
  attribute: string | null;
  value: string | null;
  status: string;
  ts: string;
  reason: string | null;
  replaced_value: string | null;
}

export interface ProjectDetail {
  ok: boolean;
  project: { project_id: string; project_name: string };
  records: ProjectRecord[];
  claims: ProjectClaim[];
  timeline: TimelinePoint[];
}

export interface TimelineResponse {
  project_id: string;
  verdict: string;
  timeline: TimelinePoint[];
  text: string;
}

export interface Cost {
  usd: number;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  remaining_usd: number;
  budget_usd: number;
}

/* ── session ─────────────────────────────────────────────────────────────── */

export interface Me {
  authenticated: boolean;
  demo?: boolean;
  user?: {
    user_id: string;
    company_id: string;
    email: string;
    name: string;
    role: string;
    viewer_role: string;
    company_name?: string;
    slug?: string;
  };
  company: { company_id: string; name: string; slug?: string };
  team?: TeamMember[];
}

export interface TeamMember {
  user_id: string;
  email: string;
  name: string;
  role: string;
}

/* ── upload / compose / review ───────────────────────────────────────────── */

export interface UploadReport {
  ok?: boolean;
  records: number;
  projects: number;
  people: number;
  claims: number;
  claims_by_rule: number;
  claims_by_model: number;
  suggestions?: number;
  model_calls: number;
  coverage: { documents: number; documents_with_claim: number; percent: number };
  needs_review_count: number;
  needs_review: string[];
  warnings: string[];
  attributes?: string[];
}

export interface UploadResult {
  upload_id: string;
  filename: string;
  status: "ok" | "partial" | "failed";
  report: UploadReport;
}

export interface UploadRow {
  upload_id: string;
  filename: string;
  status: string;
  created_at: string;
}

export interface ComposeResult {
  record: {
    record_id: string;
    kind: string;
    project_id: string;
    status: string;
    visibility: string;
    ts: string;
    title: string;
    body: string;
  };
  claims: { attribute: string | null; value: string | null; reason: string | null }[];
  needs_review: boolean;
}

export interface ReviewRecord {
  record_id: string;
  kind: string;
  project_id: string;
  ts: string;
  status: string;
  visibility: string;
  title: string;
  body: string;
  project_name: string | null;
  /** what the model proposed — never a claim, a human must confirm */
  suggested_attribute: string | null;
  suggested_value: string | null;
  suggested_reason: string | null;
}

export interface GraphNode {
  id: string; project_id: string; project: string;
  attribute: string | null; value: string | null; status: string; ts: string;
  kind: string; title: string | null; text: string; reason: string | null;
  replaced_value: string | null; superseded: boolean;
}
export interface GraphEdge { from: string; to: string; kind: string }
export interface GraphData {
  nodes: GraphNode[]; edges: GraphEdge[]; role: string;
  projects: { project_id: string; project: string }[];
}

export interface TraceRecord {
  id: string; kind: string; status: string; project_id: string; ts: string;
  title: string | null; text: string; score: number | null;
  stage: "cited" | "retrieved" | "set_aside"; why: string;
}
export interface TraceData {
  question: string; role: string; as_of: string | null; mode: string; verdict: string;
  value: string | null; previous_value: string | null; reason: string | null;
  text: string; project_id: string | null; records: TraceRecord[];
}
