import type {
  Answer, BenchResult, ComposeResult, Cost, Health, LogEntry, Me, Project,
  ReviewRecord, Role, SuggestionGroup, TimelineResponse, UploadResult, UploadRow,
} from "./types";

// The bundle is served by the API at /ui, so relative paths stay same-origin.
const BASE = (import.meta.env.VITE_API as string) ?? "";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  // Stable public demos are tunnelled through ngrok, whose free plan serves a
  // browser-warning interstitial unless the request opts out. Same-origin, so
  // this adds no CORS preflight.
  headers.set("ngrok-skip-browser-warning", "1");

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { credentials: "include", ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the conFluX API.");
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (Array.isArray(body?.detail)) detail = "The request was not valid.";
    } catch {
      /* keep the status text */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

/* ── reading ─────────────────────────────────────────────────────────────── */
/**
 * The server derives the role from the session. Only admins may preview other
 * roles in their workspace. Signed-out role selection is limited to demo data.
 */
export const ask = (question: string, asOf: string, previewRole?: Role | null, narrate = false) =>
  json<Answer>("/ask", {
    method: "POST",
    body: JSON.stringify({
      question,
      as_of: asOf.includes("T") ? asOf : `${asOf}T09:00:00`,
      narrate,
      ...(previewRole ? { preview_role: previewRole } : {}),
    }),
  });

const pv = (p?: Role | null, first = true) => (p ? `${first ? "?" : "&"}preview_role=${p}` : "");

export const getHealth = (preview?: Role | null) => json<Health>(`/health${pv(preview)}`);
export const getProjects = (preview?: Role | null) =>
  json<{ projects: Project[]; company?: string }>(`/projects${pv(preview)}`);
export const getSuggestions = (preview?: Role | null) =>
  json<{ groups: SuggestionGroup[] }>(`/questions${pv(preview)}`);
export const getBench = () => json<BenchResult>("/bench");
export const getLog = (limit = 30, preview?: Role | null) =>
  json<{ entries: LogEntry[]; note?: string }>(`/log?limit=${limit}${pv(preview, false)}`);
export const getGraph = (asOf: string, preview?: Role | null) =>
  json<import("./types").GraphData>(
    `/graph?as_of=${encodeURIComponent(asOf.includes("T") ? asOf : `${asOf}T23:59:59`)}${pv(preview, false)}`);
export const getTrace = (question: string, asOf: string, preview?: Role | null) =>
  json<import("./types").TraceData>(
    `/trace?question=${encodeURIComponent(question)}&as_of=${encodeURIComponent(asOf.includes("T") ? asOf : `${asOf}T09:00:00`)}${pv(preview, false)}`);
export const getCost = () => json<Cost>("/cost");
export const getProject = (projectId: string, asOf: string, preview?: Role | null) =>
  json<import("./types").ProjectDetail>(
    `/projects/${encodeURIComponent(projectId)}?as_of=${encodeURIComponent(`${asOf}T23:59:59`)}${pv(preview, false)}`);

export const getTimeline = (projectId: string, asOf: string, preview?: Role | null) =>
  json<TimelineResponse>(
    `/timeline/${encodeURIComponent(projectId)}?as_of=${encodeURIComponent(`${asOf}T09:00:00`)}${pv(preview, false)}`,
  );

/* ── session ─────────────────────────────────────────────────────────────── */
export const getMe = () => json<Me>("/auth/me");

export const signup = (body: {
  company_name: string; name: string; email: string; password: string;
}) => json<{ ok: boolean; company: { name: string } }>("/auth/signup", {
  method: "POST", body: JSON.stringify(body),
});

export const login = (email: string, password: string) =>
  json<{ ok: boolean }>("/auth/login", {
    method: "POST", body: JSON.stringify({ email, password }),
  });

export const logout = () => json<{ ok: boolean }>("/auth/logout", { method: "POST" });

/* ── upload ──────────────────────────────────────────────────────────────── */
export async function uploadWorkbook(file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  return json<UploadResult>("/uploads", { method: "POST", body: form });
}
export const getUploads = () => json<{ uploads: UploadRow[] }>("/uploads");

/* ── composer + review ───────────────────────────────────────────────────── */
export const addRecord = (body: {
  project_id: string; kind: string; body: string; title?: string;
  status?: string; visibility?: string; ts?: string;
}) => json<ComposeResult>("/records", { method: "POST", body: JSON.stringify(body) });

export const getReview = () => json<{ records: ReviewRecord[] }>("/review");

export const resolveReview = (
  recordId: string,
  body: { attribute: string; value: string; reason?: string },
) => json<{ claim_id: string }>(`/review/${recordId}`, {
  method: "POST", body: JSON.stringify(body),
});

export const dismissReview = (recordId: string) =>
  json<{ ok: boolean }>(`/review/${recordId}`, { method: "DELETE" });

/* ── team ────────────────────────────────────────────────────────────────── */
export const inviteByEmail = (email: string, role: string) =>
  json<{ ok: boolean; link: string; emailed: boolean; note: string;
         email: string; role: string; expires_in_days: number }>("/auth/invite", {
    method: "POST", body: JSON.stringify({ email, role }),
  });

export const previewInvite = (token: string) =>
  json<{ email: string; role: string; company_name: string }>(
    `/auth/invite/${encodeURIComponent(token)}`);

export const acceptInvite = (token: string, name: string, password: string) =>
  json<{ ok: boolean }>("/auth/accept-invite", {
    method: "POST", body: JSON.stringify({ token, name, password }),
  });

export const changeRole = (userId: string, role: string) =>
  json<{ ok: boolean }>(`/auth/users/${userId}`, {
    method: "PATCH", body: JSON.stringify({ role }),
  });

export const removeMember = (userId: string) =>
  json<{ ok: boolean }>(`/auth/users/${userId}`, { method: "DELETE" });

/* ── password reset ──────────────────────────────────────────────────────── */
export const forgotPassword = (email: string) =>
  json<{ ok: boolean; message: string; link?: string }>("/auth/forgot", {
    method: "POST", body: JSON.stringify({ email }),
  });

export const previewReset = (token: string) =>
  json<{ email: string }>(`/auth/reset/${encodeURIComponent(token)}`);

export const resetPassword = (token: string, password: string) =>
  json<{ ok: boolean; message: string }>("/auth/reset", {
    method: "POST", body: JSON.stringify({ token, password }),
  });
