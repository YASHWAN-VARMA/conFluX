import type {
  Answer, ComposeResult, Cost, Me, Project, ReviewRecord, Role, SuggestionGroup,
  UploadResult, UploadRow,
} from "./types";

// Same-origin by default: the bundle is served by the API itself at /ui,
// and the Vite dev server proxies the same paths to :8000.
const BASE = (import.meta.env.VITE_API as string) ?? "";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  // JSON by default; a FormData body must keep the browser's own boundary
  const headers = new Headers(init?.headers);
  if (init?.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  // Stable public demos are tunnelled through ngrok, whose free plan serves a
  // browser-warning interstitial to requests that do not opt out. Same-origin,
  // so this adds no CORS preflight.
  headers.set("ngrok-skip-browser-warning", "1");
  const res = await fetch(`${BASE}${path}`, { credentials: "include", ...init, headers });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body?.detail)) {
        // FastAPI validation errors: [{loc, msg, type}, …]
        detail = body.detail
          .map((d: { loc?: (string | number)[]; msg?: string }) =>
            `${(d.loc ?? []).slice(-1)[0] ?? ""}: ${d.msg ?? ""}`.trim())
          .join("; ");
      }
    } catch {
      /* not json */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const ask = (
  question: string,
  role: Role,
  asOf: string,
  extra: { narrate?: boolean } = {},
): Promise<Answer> =>
  json<Answer>("/ask", {
    method: "POST",
    body: JSON.stringify({ question, role, as_of: `${asOf}T09:00:00`, ...extra }),
  });

export const getProjects = () => json<{ projects: Project[] }>("/projects");
export const getSuggestions = () => json<{ groups: SuggestionGroup[] }>("/questions");
export const getHealth = () =>
  json<{ ok: boolean; records: number; claims: number; model: string; company: string }>(
    "/health");
export const getBench = () =>
  json<{ summary: Record<string, number> }>("/bench");

// ── session ────────────────────────────────────────────────────────────────
export const getMe = () => json<Me>("/auth/me");

export const signup = (body: {
  company_name: string; name: string; email: string; password: string;
}) => json<{ ok: boolean; company: { name: string } }>("/auth/signup", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const login = (email: string, password: string) =>
  json<{ ok: boolean }>("/auth/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

export const logout = () => json<{ ok: boolean }>("/auth/logout", { method: "POST" });

// ── upload ─────────────────────────────────────────────────────────────────
export async function uploadWorkbook(file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  return json<UploadResult>("/uploads", { method: "POST", body: form });
}

export const getUploads = () => json<{ uploads: UploadRow[] }>("/uploads");
export const getCost = () => json<Cost>("/cost");

// ── team ───────────────────────────────────────────────────────────────────
export const inviteMember = (body: {
  email: string; name: string; password: string; role: string;
}) => json<{ ok: boolean }>("/auth/invite", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const changeRole = (userId: string, role: string) =>
  json<{ ok: boolean }>(`/auth/users/${userId}`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role }),
  });

export const removeMember = (userId: string) =>
  json<{ ok: boolean }>(`/auth/users/${userId}`, { method: "DELETE" });

// ── composer + review ──────────────────────────────────────────────────────
export const addRecord = (body: {
  project_id: string; kind: string; body: string; title?: string;
  status?: string; visibility?: string; ts?: string;
}) => json<ComposeResult>("/records", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const getReview = () => json<{ records: ReviewRecord[] }>("/review");

export const resolveReview = (
  recordId: string,
  body: { attribute: string; value: string; reason?: string },
) => json<{ claim_id: string }>(`/review/${recordId}`, {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const dismissReview = (recordId: string) =>
  json<{ ok: boolean }>(`/review/${recordId}`, { method: "DELETE" });

// ── invites + password reset ───────────────────────────────────────────────
export const inviteByEmail = (email: string, role: string) =>
  json<{ ok: boolean; link: string; emailed: boolean; note: string;
         email: string; role: string; expires_in_days: number }>("/auth/invite", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, role }),
  });

export const previewInvite = (token: string) =>
  json<{ email: string; role: string; company_name: string }>(
    `/auth/invite/${encodeURIComponent(token)}`);

export const acceptInvite = (token: string, name: string, password: string) =>
  json<{ ok: boolean }>("/auth/accept-invite", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, name, password }),
  });

export const forgotPassword = (email: string) =>
  json<{ ok: boolean; message: string; link?: string }>("/auth/forgot", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });

export const previewReset = (token: string) =>
  json<{ email: string }>(`/auth/reset/${encodeURIComponent(token)}`);

export const resetPassword = (token: string, password: string) =>
  json<{ ok: boolean; message: string }>("/auth/reset", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, password }),
  });
